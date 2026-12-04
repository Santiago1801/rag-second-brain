import { getJson } from "../../shared/api/client";
import type { AIProviderHealth, SystemHealth } from "../../shared/types/health";

export function fetchSystemHealth(signal?: AbortSignal): Promise<SystemHealth> {
  return getJson<SystemHealth>("/api/v1/health", signal);
}

export function fetchAIProviderHealth(signal?: AbortSignal): Promise<AIProviderHealth> {
  return getJson<AIProviderHealth>("/api/v1/health/ai", signal);
}
