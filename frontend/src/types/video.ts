export interface CaptionOption {
  language: string;
  source: "manual" | "auto";
  name: string | null;
}

export interface Video {
  id: number;
  youtube_video_id: string;
  url: string;
  title: string | null;
  channel: string | null;
  duration_seconds: number | null;
  thumbnail_url: string | null;
  language: string | null;
  created_at: string;
  has_transcript: boolean;
  captions: CaptionOption[] | null;
}

export interface TranscriptSegment {
  index: number;
  text: string;
  start_seconds: number | null;
  end_seconds: number | null;
  timestamp_url: string | null;
}

export interface Transcript {
  id: number;
  video_id: number;
  acquisition_method: string;
  provenance: string;
  language: string | null;
  created_at: string;
  segment_count: number;
  has_timestamps: boolean;
  warnings: string[];
  segments: TranscriptSegment[];
}
