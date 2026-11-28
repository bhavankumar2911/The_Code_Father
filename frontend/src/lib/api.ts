// API client. Owner: P5 (Team C).
// NEXT_PUBLIC_USE_MOCKS=true serves src/mocks/* so the UI works without the backend.

import commentsMock from "@/mocks/comments.json";
import settingsMock from "@/mocks/settings.json";
import suggestionsMock from "@/mocks/suggestions.json";
import type { Comment, Platform, Post, Settings, Suggestion, SuggestionBatch } from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Fehler ${res.status}`);
  }
  return res.json() as Promise<T>;
}

let mockSettings = settingsMock as Settings;

export function imageSrc(url: string): string {
  return url.startsWith("http") ? url : `${API_BASE}${url}`;
}

export async function getSuggestions(date?: string): Promise<SuggestionBatch> {
  if (USE_MOCKS) {
    const batch = suggestionsMock as SuggestionBatch;
    return { ...batch, suggestions: batch.suggestions.slice(0, mockSettings.suggestion_count) };
  }
  return request(`/suggestions${date ? `?date=${date}` : ""}`);
}

export async function generateSuggestions(): Promise<SuggestionBatch> {
  if (USE_MOCKS) return getSuggestions();
  return request("/suggestions", { method: "POST", body: JSON.stringify({}) });
}

export async function getSuggestion(id: string): Promise<Suggestion> {
  if (USE_MOCKS) {
    const s = (suggestionsMock as SuggestionBatch).suggestions.find((x) => x.id === id);
    if (!s) throw new Error("Vorschlag nicht gefunden.");
    return s;
  }
  return request(`/suggestions/${id}`);
}

export async function reviseSuggestion(id: string, instruction: string): Promise<Suggestion> {
  if (USE_MOCKS) {
    const current = await getSuggestion(id);
    return {
      ...current,
      id: `${id}-v${current.version + 1}`,
      version: current.version + 1,
      parent_id: id,
      rationale: `${current.rationale} (Mock: Änderungswunsch "${instruction}" nicht umgesetzt.)`,
    };
  }
  return request(`/suggestions/${id}/revise`, {
    method: "POST",
    body: JSON.stringify({ instruction, regenerate_image: false }),
  });
}

export async function createPosts(suggestionIds: string[], platforms: Platform[]): Promise<Post[]> {
  if (USE_MOCKS) {
    return suggestionIds.flatMap((sid) =>
      platforms.map((platform) => ({
        id: `mock-${sid}-${platform}`,
        suggestion_id: sid,
        platform,
        status: "dry_run" as const,
        scheduled_at: null,
        published_at: new Date().toISOString(),
        meta_post_id: null,
        permalink: null,
        error: null,
      })),
    );
  }
  return request("/posts", {
    method: "POST",
    body: JSON.stringify({ suggestion_ids: suggestionIds, platforms }),
  });
}

export async function getPosts(): Promise<Post[]> {
  if (USE_MOCKS) return [];
  return request("/posts");
}

export async function getSettings(): Promise<Settings> {
  if (USE_MOCKS) return mockSettings;
  return request("/settings");
}

export async function saveSettings(settings: Settings): Promise<Settings> {
  if (USE_MOCKS) {
    mockSettings = settings;
    return settings;
  }
  return request("/settings", { method: "PUT", body: JSON.stringify(settings) });
}

export async function getComments(): Promise<Comment[]> {
  if (USE_MOCKS) return commentsMock as Comment[];
  return request("/comments");
}

export async function replyToComment(id: string, text: string): Promise<Comment> {
  if (USE_MOCKS) {
    const c = (commentsMock as Comment[]).find((x) => x.id === id);
    if (!c) throw new Error("Kommentar nicht gefunden.");
    return { ...c, drafted_reply: text, replied: true };
  }
  return request(`/comments/${id}/reply`, { method: "POST", body: JSON.stringify({ text }) });
}
