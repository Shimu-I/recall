import type { HealthResponse, SystemStatusResponse } from "../types/system";
import type { DashboardStats, NoteSummary, QueueJob, SettingsChange, SettingsInfo } from "../types/app";
import type { Detail, Job, Mode, Note, NotesDocument, SourceSegment } from "../types/notes";
import type { Transcript, Video } from "../types/video";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  options: { signal?: AbortSignal; method?: string; body?: unknown } = {},
): Promise<T> {
  const { signal, method = "GET", body } = options;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      signal,
      headers:
        body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError")
      throw error;
    throw new ApiError(
      "Cannot reach the Recall backend. Is it running on port 8000?",
    );
  }
  if (!response.ok) {
    let message = `Backend returned an error (HTTP ${response.status}).`;
    try {
      const payload = (await response.json()) as {
        error?: { message?: string };
      };
      if (payload.error?.message) message = payload.error.message;
    } catch {
      // Non-JSON error body: keep the generic message.
    }
    throw new ApiError(message, response.status);
  }
  return (await response.json()) as T;
}

export const api = {
  health: (signal?: AbortSignal) =>
    request<HealthResponse>("/health", { signal }),
  systemStatus: (signal?: AbortSignal) =>
    request<SystemStatusResponse>("/system/status", { signal }),
  submitVideo: (url: string) =>
    request<Video>("/videos", { method: "POST", body: { url } }),
  getTranscript: (videoId: number) =>
    request<Transcript>(`/videos/${videoId}/transcript`),
  fetchTranscript: (videoId: number, language: string | null) =>
    request<Transcript>(`/videos/${videoId}/transcript`, {
      method: "POST",
      body: { language },
    }),
  uploadTranscript: (videoId: number, content: string) =>
    request<Transcript>(`/videos/${videoId}/transcript/upload`, {
      method: "POST",
      body: { content },
    }),
  generateNotes: (
    videoId: number,
    options: {
      mode: Mode;
      detail: Detail;
      include_description_links: boolean;
      llm_verification: boolean;
    },
  ) =>
    request<Job>(`/videos/${videoId}/generate`, {
      method: "POST",
      body: options,
    }),
  getJob: (jobId: number) => request<Job>(`/jobs/${jobId}`),
  cancelJob: (jobId: number) =>
    request<Job>(`/jobs/${jobId}/cancel`, { method: "POST" }),
  retryJob: (jobId: number) =>
    request<Job>(`/jobs/${jobId}/retry`, { method: "POST" }),
  getNote: (noteId: number) => request<Note>(`/notes/${noteId}`),
  getNoteSegments: (noteId: number) => request<SourceSegment[]>(`/notes/${noteId}/segments`),
  verifyNote: (noteId: number) => request<Note>(`/notes/${noteId}/verify`, { method: "POST" }),
  dashboard: (signal?: AbortSignal) => request<DashboardStats>("/dashboard", { signal }),
  listNotes: (signal?: AbortSignal) => request<NoteSummary[]>("/notes", { signal }),
  updateNote: (noteId: number, content: NotesDocument) =>
    request<Note>(`/notes/${noteId}`, { method: "PUT", body: { content } }),
  deleteNote: async (noteId: number): Promise<void> => {
    await fetch(`/api/notes/${noteId}`, { method: "DELETE" });
  },
  listJobs: (signal?: AbortSignal) => request<QueueJob[]>("/jobs", { signal }),
  getSettings: (signal?: AbortSignal) => request<SettingsInfo>("/settings", { signal }),
  updateSettings: (changes: SettingsChange) =>
    request<SettingsInfo>("/settings", { method: "PUT", body: changes }),
};
