import { getSessionId, reportRejectedSession } from "./session";

const DEFAULT_API_BASE_URL = "http://localhost:8000";

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL;
  if (configured && configured.trim().length > 0) {
    return configured.replace(/\/+$/, "");
  }
  return DEFAULT_API_BASE_URL;
}

function buildUrl(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${getApiBaseUrl()}${normalizedPath}`;
}

async function fetchWithSession(path: string, init: RequestInit): Promise<Response> {
  const sessionId = getSessionId();
  const response = await fetch(buildUrl(path), { ...init, credentials: "include" });
  if (response.status === 401) {
    reportRejectedSession(sessionId);
  }
  return response;
}

async function extractErrorMessage(response: Response, path: string): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string" && data.detail.trim().length > 0) {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0] as { msg?: unknown };
      if (typeof first.msg === "string") {
        return first.msg;
      }
    }
  } catch {
    // Fall back to generic status message when response body is not JSON.
  }
  return `Request to ${path} failed with status ${response.status}.`;
}

async function requestJson<T>(
  method: "GET" | "POST" | "PUT" | "DELETE",
  path: string,
  options?: { body?: unknown; signal?: AbortSignal },
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
  };
  let serializedBody: string | undefined;

  if (options?.body !== undefined) {
    headers["Content-Type"] = "application/json";
    serializedBody = JSON.stringify(options.body);
  }

  const response = await fetchWithSession(path, {
    method,
    headers,
    body: serializedBody,
    signal: options?.signal,
  });

  if (!response.ok) {
    const message = await extractErrorMessage(response, path);
    throw new ApiError(message, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  return requestJson<T>("GET", path, { signal });
}

export function postJson<TResponse, TBody = unknown>(
  path: string,
  body: TBody,
  signal?: AbortSignal,
): Promise<TResponse> {
  return requestJson<TResponse>("POST", path, { body, signal });
}

export function putJson<TResponse, TBody = unknown>(
  path: string,
  body: TBody,
  signal?: AbortSignal,
): Promise<TResponse> {
  return requestJson<TResponse>("PUT", path, { body, signal });
}

export function deleteRequest(path: string, signal?: AbortSignal): Promise<void> {
  return requestJson<void>("DELETE", path, { signal });
}

export function deleteJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  return requestJson<T>("DELETE", path, { signal });
}

function parseFilenameFromContentDisposition(
  headerValue: string | null,
  fallbackFilename: string,
): string {
  if (!headerValue) {
    return fallbackFilename;
  }
  const utf8Match = /filename\*=UTF-8''([^;]+)/i.exec(headerValue);
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1].trim());
    } catch {
      return utf8Match[1].trim();
    }
  }
  const basicMatch = /filename="?([^";]+)"?/i.exec(headerValue);
  if (basicMatch?.[1]) {
    return basicMatch[1].trim();
  }
  return fallbackFilename;
}

export async function downloadBlob(
  path: string,
  signal?: AbortSignal,
): Promise<{ blob: Blob; filename: string }> {
  const response = await fetchWithSession(path, {
    method: "GET",
    signal,
  });

  if (!response.ok) {
    const message = await extractErrorMessage(response, path);
    throw new ApiError(message, response.status);
  }

  const blob = await response.blob();
  const filename = parseFilenameFromContentDisposition(
    response.headers.get("Content-Disposition"),
    "second-brain-backup.zip",
  );
  return { blob, filename };
}

export async function postFormData<TResponse>(
  path: string,
  formData: FormData,
  signal?: AbortSignal,
): Promise<TResponse> {
  const response = await fetchWithSession(path, {
    method: "POST",
    headers: {
      Accept: "application/json",
    },
    body: formData,
    signal,
  });

  if (!response.ok) {
    const message = await extractErrorMessage(response, path);
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as TResponse;
}
