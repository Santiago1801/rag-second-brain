import { useCallback, useEffect, useState } from "react";

import type { AIProviderHealth, SystemHealth } from "../../shared/types/health";
import { fetchAIProviderHealth, fetchSystemHealth } from "../services/healthService";

export interface SystemStatusState {
  systemHealth: SystemHealth | null;
  aiHealth: AIProviderHealth | null;
  isLoading: boolean;
  error: string | null;
  lastCheckedAt: string | null;
  refresh: () => void;
}

export function useSystemStatus(): SystemStatusState {
  const [systemHealth, setSystemHealth] = useState<SystemHealth | null>(null);
  const [aiHealth, setAiHealth] = useState<AIProviderHealth | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState<number>(0);

  const refresh = useCallback(() => {
    setReloadToken((prev) => prev + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let isActive = true;

    async function loadStatus() {
      setIsLoading(true);
      setError(null);

      try {
        const [sysResult, aiResult] = await Promise.all([
          fetchSystemHealth(controller.signal),
          fetchAIProviderHealth(controller.signal),
        ]);
        if (!isActive) return;
        setSystemHealth(sysResult);
        setAiHealth(aiResult);
        setLastCheckedAt(new Date().toLocaleTimeString());
      } catch (err: unknown) {
        if (!isActive || (err instanceof DOMException && err.name === "AbortError")) {
          return;
        }
        const message =
          err instanceof Error ? err.message : "Could not reach backend health endpoints.";
        setError(message);
        setSystemHealth(null);
        setAiHealth(null);
      } finally {
        if (isActive) {
          setIsLoading(false);
        }
      }
    }

    void loadStatus();

    return () => {
      isActive = false;
      controller.abort();
    };
  }, [reloadToken]);

  return {
    systemHealth,
    aiHealth,
    isLoading,
    error,
    lastCheckedAt,
    refresh,
  };
}
