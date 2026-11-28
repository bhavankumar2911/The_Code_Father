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
}

export interface Settings {
  suggestion_count: number;
  posting_days: Weekday[];
  posting_time: string | null;
  platforms: Platform[];
  nudge: NudgeConfig;
  language: "de";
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
  { key: "mon", label: "Mo" },
  { key: "tue", label: "Di" },
  { key: "wed", label: "Mi" },
  { key: "thu", label: "Do" },
  { key: "fri", label: "Fr" },
  { key: "sat", label: "Sa" },
  { key: "sun", label: "So" },
];
