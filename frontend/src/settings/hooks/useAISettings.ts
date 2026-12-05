import { useCallback, useEffect, useState } from "react";

import type {
  AISettings,
  TestAIConnectionPayload,
  TestAIConnectionResult,
  UpdateAISettingsPayload,
} from "../../shared/types/settings";
import {
  fetchAISettings,
  resetAISettings,
  testAIConnection,
  updateAISettings,
} from "../services/settingsService";

export interface UseAISettingsState {
  settings: AISettings | null;
  isLoading: boolean;
  isSaving: boolean;
  isTesting: boolean;
  isResetting: boolean;
  error: string | null;
  successMessage: string | null;
  testResult: TestAIConnectionResult | null;
  saveSettings: (payload: UpdateAISettingsPayload) => Promise<boolean>;
  resetSettings: () => Promise<boolean>;
  testConnection: (payload: TestAIConnectionPayload) => Promise<TestAIConnectionResult | null>;
  clearFeedback: () => void;
  reload: () => void;
}

export function useAISettings(onConfigChanged?: () => void): UseAISettingsState {
  const [settings, setSettings] = useState<AISettings | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [isTesting, setIsTesting] = useState<boolean>(false);
  const [isResetting, setIsResetting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<TestAIConnectionResult | null>(null);
  const [reloadToken, setReloadToken] = useState<number>(0);

  const reload = useCallback(() => {
    setReloadToken((prev) => prev + 1);
  }, []);

  const clearFeedback = useCallback(() => {
    setError(null);
    setSuccessMessage(null);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let isActive = true;

    async function load() {
      setIsLoading(true);
      setError(null);
      try {
        const result = await fetchAISettings(controller.signal);
        if (!isActive) return;
        setSettings(result);
      } catch (err: unknown) {
        if (!isActive || (err instanceof DOMException && err.name === "AbortError")) {
          return;
        }
        setError(err instanceof Error ? err.message : "Could not load AI provider settings.");
      } finally {
        if (isActive) {
          setIsLoading(false);
        }
      }
    }

    void load();
    return () => {
      isActive = false;
      controller.abort();
    };
  }, [reloadToken]);

  const saveSettings = useCallback(
    async (payload: UpdateAISettingsPayload): Promise<boolean> => {
      setIsSaving(true);
      setError(null);
      setSuccessMessage(null);
      try {
        const updated = await updateAISettings(payload);
        setSettings(updated);
        setSuccessMessage(
          "AI provider configuration saved locally to data/settings.json and applied immediately.",
        );
        onConfigChanged?.();
        return true;
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to save AI provider settings.");
        return false;
      } finally {
        setIsSaving(false);
      }
    },
    [onConfigChanged],
  );

  const resetSettings = useCallback(async (): Promise<boolean> => {
    setIsResetting(true);
    setError(null);
    setSuccessMessage(null);
    setTestResult(null);
    try {
      const defaults = await resetAISettings();
      setSettings(defaults);
      setSuccessMessage("Local override cleared. Active configuration now uses .env defaults.");
      onConfigChanged?.();
      return true;
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to reset AI provider settings.");
      return false;
    } finally {
      setIsResetting(false);
    }
  }, [onConfigChanged]);

  const testConnection = useCallback(
    async (payload: TestAIConnectionPayload): Promise<TestAIConnectionResult | null> => {
      setIsTesting(true);
      setError(null);
      try {
        const result = await testAIConnection(payload);
        setTestResult(result);
        return result;
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Connection test request failed.");
        setTestResult(null);
        return null;
      } finally {
        setIsTesting(false);
      }
    },
    [],
  );

  return {
    settings,
    isLoading,
    isSaving,
    isTesting,
    isResetting,
    error,
    successMessage,
    testResult,
    saveSettings,
    resetSettings,
    testConnection,
    clearFeedback,
    reload,
  };
}
