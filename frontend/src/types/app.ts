export interface NoteSummary {
  id: number;
  video_id: number;
  video_title: string | null;
  channel: string | null;
  thumbnail_url: string | null;
  video_url: string;
  transcript_language: string | null;
  exports: string[];
  generation_mode: string;
  detail_level: string;
  model_name: string;
  verification_status: string;
  created_at: string;
  updated_at: string;
}

export interface CurrentJob {
  id: number;
  video_id: number;
  video_title: string | null;
  channel: string | null;
  thumbnail_url: string | null;
  status: string;
  stage: string | null;
  progress_current: number | null;
  progress_total: number | null;
  error_message: string | null;
}

export interface DashboardStats {
  total_videos: number;
  total_notes: number;
  total_resources: number;
  active_jobs: number;
  failed_jobs: number;
  recent_videos: {
    id: number;
    title: string | null;
    channel: string | null;
    thumbnail_url: string | null;
    has_transcript: boolean;
    created_at: string;
  }[];
  current_job: CurrentJob | null;
  recent_notes: {
    id: number;
    video_title: string | null;
    channel: string | null;
    thumbnail_url: string | null;
    verification_status: string;
    created_at: string;
  }[];
  recent_activity: { id: number; video_title: string | null; status: string; stage: string | null; updated_at: string }[];
}

export interface SettingsInfo {
  ollama_model: string;
  ollama_num_ctx: number;
  ollama_max_output_tokens: number;
  chunk_target_words: number;
  chunk_overlap_segments: number;
  ollama_reachable: boolean;
  installed_models: string[];
  model_installed: boolean;
}

export type SettingsChange = Partial<
  Pick<
    SettingsInfo,
    "ollama_model" | "ollama_num_ctx" | "ollama_max_output_tokens" | "chunk_target_words" | "chunk_overlap_segments"
  >
>;

export interface QueueJob {
  id: number;
  video_id: number;
  status: string;
  stage: string | null;
  error_message: string | null;
  progress_current: number | null;
  progress_total: number | null;
  note_id: number | null;
  attempts: number;
  cancel_requested: boolean;
  params: { mode?: string; detail?: string; model?: string };
  created_at: string;
  updated_at: string;
}
