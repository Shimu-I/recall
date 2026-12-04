import type { HealthResponse, SystemStatusResponse } from "../types/system";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("Cannot reach the Recall backend. Is it running on port 8000?");
  }
  if (!response.ok) {
    throw new ApiError(`Backend returned an error (HTTP ${response.status}).`, response.status);
  }
  return (await response.json()) as T;
}

export const api = {
  health: (signal?: AbortSignal) => request<HealthResponse>("/health", signal),
  systemStatus: (signal?: AbortSignal) => request<SystemStatusResponse>("/system/status", signal),
};
