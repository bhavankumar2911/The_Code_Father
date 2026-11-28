// Mirrors backend/app/schemas.py (the shared contract, owned by P1).
// When P1 changes a schema, update this file in the same PR.

export type Weekday = "mon" | "tue" | "wed" | "thu" | "fri" | "sat" | "sun";
export type Platform = "instagram" | "facebook";

export interface Suggestion {
  id: string;
  batch_id: string;
  date: string;
  idea: string;
  caption_de: string;
  hashtags: string[];
  image_url: string;
  image_source: "owner_photo" | "owner_photo_ai_edited" | "ai_generated";
  source_photo_id: string | null;
  recommended_time: string;
  rationale: string;
  context_refs: string[];
  version: number;
  parent_id: string | null;
}

export interface SuggestionBatch {
  batch_id: string;
  date: string;
  suggestions: Suggestion[];
}

export interface NudgeConfig {
  enabled: boolean;
  time: string;
  days: Weekday[];
  message: string;
  telegram_chat_id: number | null;
  /** Optional until the backend contract (schemas.py) has them: how often per day, and the gap in hours. */
  times_per_day?: number;
  interval_hours?: number;
}

export const DEFAULT_TIMES_PER_DAY = 1;
export const DEFAULT_INTERVAL_HOURS = 3;

export interface Settings {
  suggestion_count: number;
  posting_days: Weekday[];
  posting_time: string | null;
  platforms: Platform[];
  nudge: NudgeConfig;
  language: "de";
}

export interface MediaItem {
  id: string;
  filename: string;
  url: string;
  uploaded_at: string;
  source: "upload" | "telegram" | "generated";
}

export interface Post {
  id: string;
  suggestion_id: string;
  platform: Platform;
  status: "scheduled" | "publishing" | "published" | "failed" | "dry_run";
  scheduled_at: string | null;
  published_at: string | null;
  meta_post_id: string | null;
  permalink: string | null;
  error: string | null;
}

export interface Comment {
  id: string;
  platform: Platform;
  post_id: string;
  author: string;
  text: string;
  created_at: string;
  drafted_reply: string | null;
  replied: boolean;
}

export const WEEKDAYS: { key: Weekday; label: string }[] = [
  { key: "mon", label: "Mon" },
  { key: "tue", label: "Tue" },
  { key: "wed", label: "Wed" },
  { key: "thu", label: "Thu" },
  { key: "fri", label: "Fri" },
  { key: "sat", label: "Sat" },
  { key: "sun", label: "Sun" },
];
