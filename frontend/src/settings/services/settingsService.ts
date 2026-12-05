import { deleteJson, getJson, postJson, putJson } from "../../shared/api/client";
import type {
  AISettings,
  TestAIConnectionPayload,
  TestAIConnectionResult,
  UpdateAISettingsPayload,
} from "../../shared/types/settings";

export function fetchAISettings(signal?: AbortSignal): Promise<AISettings> {
  return getJson<AISettings>("/api/v1/settings/ai", signal);
}

export function updateAISettings(
  payload: UpdateAISettingsPayload,
  signal?: AbortSignal,
): Promise<AISettings> {
  return putJson<AISettings, UpdateAISettingsPayload>("/api/v1/settings/ai", payload, signal);
}

export function resetAISettings(signal?: AbortSignal): Promise<AISettings> {
  return deleteJson<AISettings>("/api/v1/settings/ai", signal);
}

export function testAIConnection(
  payload: TestAIConnectionPayload,
  signal?: AbortSignal,
): Promise<TestAIConnectionResult> {
  return postJson<TestAIConnectionResult, TestAIConnectionPayload>(
    "/api/v1/settings/ai/test",
    payload,
    signal,
  );
}
