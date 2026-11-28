// API client. Owner: P5 (Team C).
// NEXT_PUBLIC_USE_MOCKS=true serves src/mocks/* so the UI works without the backend.

import type React from "react";
import commentsMock from "@/mocks/comments.json";
import settingsMock from "@/mocks/settings.json";
import suggestionsMock from "@/mocks/suggestions.json";
import type { Comment, MediaItem, Platform, Post, Settings, Suggestion, SuggestionBatch } from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Error ${res.status}`);
  }
  return res.json() as Promise<T>;
}

let mockSettings = settingsMock as Settings;

export function imageSrc(url: string): string {
  if (url.startsWith("http")) return url;
  // Mock mode: the fixture photos are not in the repo, so use the sample photos in public/mock.
  const fixture = USE_MOCKS && url.match(/fixture-(\d+)\.jpg(\?.*)?$/);
  if (fixture) return `/mock/fixture-${fixture[1]}.jpg`;
  return `${API_BASE}${url}`;
}

// Mock mode only: "edited" images carry a CSS filter in ?fx=..., so image edits are visible without the backend.
export function imageStyle(url: string): React.CSSProperties | undefined {
  const fx = USE_MOCKS ? url.match(/[?&]fx=([^&]+)/) : null;
  return fx ? { filter: decodeURIComponent(fx[1]) } : undefined;
}

function mockImageEdit(url: string, instruction: string): string {
  const ask = instruction.toLowerCase();
  const [base, query = ""] = url.split("?");
  const prev = decodeURIComponent(query.match(/fx=([^&]+)/)?.[1] ?? "");
  let fx = "";
  if (/bright|light|warm/.test(ask)) fx = "brightness(1.12) saturate(1.25) sepia(0.15)";
  else if (/clean|background|sharp|clear/.test(ask)) fx = "contrast(1.12) saturate(0.9)";
  else if (/fest|christmas|cozy|dark|moody/.test(ask)) fx = "brightness(0.92) sepia(0.3) saturate(1.3) hue-rotate(-10deg)";
  else fx = "saturate(1.35) contrast(1.05)";
  return `${base}?fx=${encodeURIComponent(`${prev} ${fx}`.trim())}`;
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

// Mock mode: revisions are kept here so a suggestion can be revised many times in a row.
const mockRevisions = new Map<string, Suggestion>();

// Mock mode only: applies simple keyword rules so the chat feels alive without the backend.
function mockRewrite(s: Suggestion, instruction: string): Pick<Suggestion, "caption_de" | "hashtags"> {
  const ask = instruction.toLowerCase();
  let caption = s.caption_de;
  let hashtags = s.hashtags;
  if (/short|brief|trim/.test(ask)) caption = caption.split(/(?<=[.!?])\s/)[0];
  if (/emoji/.test(ask)) caption = `☕🍂 ${caption} 🥐✨`;
  if (/vegan/.test(ask)) caption += "\n\n🌱 Also available as a vegan option.";
  if (/call to action|cta|visit|come/.test(ask)) caption += "\n\n👉 Come by, we would love to see you!";
  if (/playful|fun|witty/.test(ask)) caption = `Psst… ${caption} 😉`;
  if (/cozy|warm/.test(ask)) caption = `Cozy weather alert! 🧣 ${caption}`;
  if (/hashtag/.test(ask)) hashtags = [...hashtags, "#kaffeeliebe", "#cafevibes"];
  if (caption === s.caption_de && hashtags === s.hashtags) caption += `\n\n(${instruction})`;
  return { caption_de: caption, hashtags };
}

export async function getSuggestion(id: string): Promise<Suggestion> {
  if (USE_MOCKS) {
    const s =
      mockRevisions.get(id) ?? (suggestionsMock as SuggestionBatch).suggestions.find((x) => x.id === id);
    if (!s) throw new Error("Suggestion not found.");
    return s;
  }
  return request(`/suggestions/${id}`);
}

/** The owner's own photos (not AI images), newest first. The owner can pick one for a post. */
export async function getPhotoLibrary(): Promise<MediaItem[]> {
  if (USE_MOCKS) {
    return [1, 2, 3].map((n) => ({
      id: `fixture-${n}`,
      filename: `fixture-${n}.jpg`,
      url: `/media/files/fixture-${n}.jpg`,
      uploaded_at: "2026-11-28T08:00:00Z",
      source: "upload" as const,
    }));
  }
  const all = await request<MediaItem[]>("/media");
  return all.filter((m) => m.source !== "generated");
}

export async function reviseSuggestion(
  id: string,
  instruction: string,
  regenerateImage = false,
  photoId?: string,
): Promise<Suggestion> {
  if (USE_MOCKS) {
    const current = await getSuggestion(id);
    await new Promise((r) => setTimeout(r, 900)); // pretend the AI is thinking
    const photo = photoId ? (await getPhotoLibrary()).find((m) => m.id === photoId) : undefined;
    const revised: Suggestion = {
      ...current,
      ...(photo
        ? { image_url: photo.url, image_source: "owner_photo" as const, source_photo_id: photo.id }
        : regenerateImage
        ? {
            image_url: mockImageEdit(current.image_url, instruction),
            image_source: current.image_source === "ai_generated" ? current.image_source : ("owner_photo_ai_edited" as const),
          }
        : mockRewrite(current, instruction)),
      id: `${id}-v${current.version + 1}`,
      version: current.version + 1,
      parent_id: id,
    };
    mockRevisions.set(revised.id, revised);
    return revised;
  }
  return request(`/suggestions/${id}/revise`, {
    method: "POST",
    body: JSON.stringify({ instruction, regenerate_image: regenerateImage, ...(photoId ? { photo_id: photoId } : {}) }),
  });
}

const mockPosts: Post[] = [];

export async function createPosts(suggestionIds: string[], platforms: Platform[]): Promise<Post[]> {
  if (USE_MOCKS) {
    const created = suggestionIds.flatMap((sid) =>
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
    mockPosts.unshift(...created);
    return created;
  }
  return request("/posts", {
    method: "POST",
    body: JSON.stringify({ suggestion_ids: suggestionIds, platforms }),
  });
}

export async function getPosts(): Promise<Post[]> {
  if (USE_MOCKS) return [...mockPosts];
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

/** Sends the saved reminder to Telegram right now. Throws with a readable reason if it cannot. */
export async function sendTestNudge(): Promise<void> {
  if (USE_MOCKS) {
    await new Promise((r) => setTimeout(r, 700));
    if (!mockSettings.nudge.telegram_chat_id) throw new Error("No Telegram chat is linked yet. Send /start to the bot first.");
    return;
  }
  await request("/nudge/test", { method: "POST" });
}

export async function getComments(): Promise<Comment[]> {
  if (USE_MOCKS) return commentsMock as Comment[];
  return request("/comments");
}

export async function replyToComment(id: string, text: string): Promise<Comment> {
  if (USE_MOCKS) {
    const c = (commentsMock as Comment[]).find((x) => x.id === id);
    if (!c) throw new Error("Comment not found.");
    return { ...c, drafted_reply: text, replied: true };
  }
  return request(`/comments/${id}/reply`, { method: "POST", body: JSON.stringify({ text }) });
}
