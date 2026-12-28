import { getJson, postJson } from "../../shared/api/client";
import type { AuthStatus, LoginPayload } from "../../shared/types/auth";

export function fetchAuthStatus(signal?: AbortSignal): Promise<AuthStatus> {
  return getJson<AuthStatus>("/api/v1/auth/status", signal);
}

export function login(payload: LoginPayload): Promise<void> {
  return postJson<void, LoginPayload>("/api/v1/auth/login", payload);
}

export function logout(): Promise<void> {
  return postJson<void>("/api/v1/auth/logout", {});
}
