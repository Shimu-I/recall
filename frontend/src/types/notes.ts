export type Mode = "strict" | "organized";
export type Detail = "concise" | "balanced" | "detailed";

export interface Block {
  type:
    | "paragraph"
    | "bullets"
    | "steps"
    | "definition"
    | "highlight"
    | "table"
    | "code"
    | "example"
    | "warning";
  text: string | null;
  items: string[];
  term: string | null;
  headers: string[];
  rows: string[][];
  emphasis: "explicit" | "extracted" | null;
  uncertain: boolean;
  source_segments: number[];
  verification_status: "unverified" | "supported" | "needs_review";
  verification_notes: string[];
}

export interface Section {
  heading: string;
  start_seconds: number | null;
  end_seconds: number | null;
  blocks: Block[];
}

export interface ResourceEntry {
  name: string | null;
  url: string;
  description: string | null;
  source: "transcript" | "description";
  timestamp_seconds: number | null;
  context: string | null;
  mentions: number;
  verified: boolean | null;
}

export interface NotesDocument {
  metadata: {
    video_title: string | null;
    video_url: string;
    youtube_video_id: string;
    mode: Mode;
    detail: Detail;
    model: string;
    prompt_version: string;
  };
  sections: Section[];
  key_takeaways: { text: string; source_segments: number[] }[];
  resources: ResourceEntry[];
  warnings: string[];
  verification_status: "not_verified" | "verified" | "needs_review";
  verification: {
    blocks: number;
    supported: number;
    needs_review: number;
    resources_checked: number;
    resources_unverified: number;
    second_pass_used: boolean;
  } | null;
}

export interface SourceSegment {
  index: number;
  text: string;
  start_seconds: number | null;
  timestamp_url: string | null;
}

export interface Note {
  id: number;
  video_id: number;
  video_title: string | null;
  generation_mode: string;
  detail_level: string;
  model_name: string;
  verification_status: string;
  content: NotesDocument;
}

export interface Job {
  id: number;
  video_id: number;
  status: string;
  stage: string | null;
  error_message: string | null;
  progress_current: number | null;
  progress_total: number | null;
  note_id: number | null;
  cancel_requested: boolean;
}
