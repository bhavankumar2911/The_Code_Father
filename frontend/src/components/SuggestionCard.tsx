"use client";

import { useEffect, useState } from "react";
import { USE_MOCKS, getPhotoLibrary, imageSrc } from "@/lib/api";
import type { MediaItem, Suggestion } from "@/lib/types";
import { PostImage } from "./PostImage";

const IMAGE_SOURCE_LABEL: Record<Suggestion["image_source"], string> = {
  owner_photo: "Your photo",
  owner_photo_ai_edited: "Your photo, edited",
  ai_generated: "AI image",
};

type Mode = "image" | "text";

const CHIPS: Record<Mode, string[]> = {
  image: ["Brighter and warmer", "Cleaner background", "More festive mood", "Add a short headline"],
  text: ["Make it shorter", "More playful tone", "Add more emojis", "Add a call to action"],
};

interface Props {
  versions: Suggestion[];
  selected: boolean;
  active: boolean;
  onToggle: () => void;
  onRevise: (instruction: string, regenerateImage: boolean, photoId?: string) => Promise<void>;
}

export function SuggestionCard({ versions, selected, active, onToggle, onRevise }: Props) {
  const [shown, setShown] = useState<number | null>(null);
  const [heart, setHeart] = useState(0);
  const [modifying, setModifying] = useState(false);
  const [mode, setMode] = useState<Mode>("image");
  const [instruction, setInstruction] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [justUpdated, setJustUpdated] = useState<Mode | null>(null);
  const [library, setLibrary] = useState<MediaItem[] | null>(null);

  // Load the owner's photo library the first time the image options are opened.
  useEffect(() => {
    if (modifying && mode === "image" && library === null) {
      getPhotoLibrary()
        .then(setLibrary)
        .catch(() => setLibrary([]));
    }
  }, [modifying, mode, library]);

  const index = Math.min(shown ?? versions.length - 1, versions.length - 1);
  const s = versions[index];
  const isLatest = index === versions.length - 1;

  function doubleTap() {
    if (!isLatest) return;
    if (!selected) onToggle();
    setHeart((h) => h + 1);
  }

  async function apply(text: string, photoId?: string) {
    const value = text.trim();
    if (!value || busy) return;
    setBusy(true);
    setError(null);
    try {
      await onRevise(value, mode === "image", photoId);
      setShown(null);
      setInstruction("");
      setModifying(false);
      setJustUpdated(mode);
    } catch (e) {
      setError(e instanceof Error ? e.message : "That did not work. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <article
      className={`flex w-[84%] shrink-0 snap-center flex-col overflow-hidden rounded-[1.75rem] bg-white transition duration-300 ${
        active ? "scale-100 opacity-100" : "scale-[0.94] opacity-70"
      } ${selected ? "shadow-[0_0_0_3px_#d4553a,0_14px_30px_-12px_rgba(212,85,58,0.6)]" : "shadow-[0_0_0_1px_#eadfcc,0_10px_24px_-14px_rgba(59,42,32,0.5)]"}`}
    >
      <div className="flex items-center gap-2.5 px-4 pb-3 pt-3.5">
        <span className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-honey to-terracotta text-sm font-bold text-white">
          M
        </span>
        <div className="min-w-0 flex-1 leading-tight">
          <p className="truncate text-sm font-semibold">cafemorgenrot</p>
          <p className="text-[11px] text-mocha">{IMAGE_SOURCE_LABEL[s.image_source]}</p>
        </div>
        <span className="rounded-full bg-sand px-2.5 py-1 text-xs font-bold">⏰ {s.recommended_time.slice(0, 5)}</span>
      </div>

      <div className="relative select-none" onDoubleClick={doubleTap}>
        <PostImage url={s.image_url} alt={s.idea} />
        {busy && mode === "image" && (
          <div className="shimmer absolute inset-0 flex items-center justify-center bg-white/60 text-sm font-bold">
            <span className="rounded-full bg-white/90 px-4 py-2 shadow">🎨 Redoing the image… about 15 seconds</span>
          </div>
        )}
        {heart > 0 && (
          <svg
            key={heart}
            className="animate-heart pointer-events-none absolute left-1/2 top-1/2 h-24 w-24 -translate-x-1/2 -translate-y-1/2 text-white drop-shadow-lg"
            viewBox="0 0 24 24"
            fill="currentColor"
          >
            <path d="M12 21s-7.5-4.6-9.6-9.3C.9 8.1 3 4.5 6.5 4.5c2 0 3.5 1 5.5 3 2-2 3.5-3 5.5-3 3.5 0 5.6 3.6 4.1 7.2C19.5 16.4 12 21 12 21z" />
          </svg>
        )}
        {selected && (
          <span className="animate-pop absolute right-3 top-3 flex h-9 w-9 items-center justify-center rounded-full bg-terracotta text-white shadow-lg">
            <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12.5l4.5 4.5L19 7.5" />
            </svg>
          </span>
        )}
        {!isLatest && (
          <span className="absolute left-3 top-3 rounded-full bg-espresso/80 px-2.5 py-1 text-[11px] font-semibold text-cream">
            Older version
          </span>
        )}
      </div>

      <div className="flex flex-col gap-3 p-4">
        <h2 className="font-display text-xl font-semibold leading-snug">{s.idea}</h2>
        <p className="whitespace-pre-line text-[0.9rem] leading-relaxed">{s.caption_de}</p>
        <p className="text-sm font-medium leading-relaxed text-terracotta">{s.hashtags.join(" ")}</p>

        <details className="group rounded-2xl bg-cream px-3.5 py-2.5 text-sm">
          <summary className="flex cursor-pointer list-none items-center gap-2 font-semibold">
            <span>💡</span> Why today?
            <span className="ml-auto text-mocha transition group-open:rotate-180">⌄</span>
          </summary>
          <p className="mt-2 leading-relaxed text-mocha">{s.rationale}</p>
        </details>

        {versions.length > 1 && (
          <div className="flex items-center justify-between rounded-full bg-cream px-1.5 py-1 text-xs font-semibold">
            <button
              disabled={index === 0}
              onClick={() => setShown(index - 1)}
              className="rounded-full px-3 py-1.5 active:bg-sand disabled:opacity-30"
            >
              ‹ Previous
            </button>
            <span className="text-mocha">
              Version {s.version} of {versions.length}
            </span>
            <button
              disabled={isLatest}
              onClick={() => setShown(index + 1)}
              className="rounded-full px-3 py-1.5 active:bg-sand disabled:opacity-30"
            >
              Next ›
            </button>
          </div>
        )}

        {isLatest && (
          <div className="rounded-2xl bg-cream p-3.5">
            {selected ? (
              <div className="animate-pop flex items-center gap-3">
                <p className="flex-1 text-sm font-semibold text-sage">✓ You will post this one</p>
                <button onClick={onToggle} className="rounded-full px-3 py-2 text-xs font-bold text-mocha active:bg-sand">
                  Undo
                </button>
                <button
                  onClick={() => {
                    onToggle();
                    setModifying(true);
                  }}
                  className="rounded-full border-2 border-espresso px-3 py-2 text-xs font-bold active:bg-sand"
                >
                  Modify
                </button>
              </div>
            ) : !modifying ? (
              <>
                <p className="text-sm font-bold">
                  {justUpdated
                    ? justUpdated === "image"
                      ? "Here is the new image. Happy with it?"
                      : "Here is the new text. Happy with it?"
                    : "Are you happy with this image?"}
                </p>
                <p className="mb-3 mt-0.5 text-xs text-mocha">Continue with it, or tell me what to improve.</p>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setJustUpdated(null);
                      onToggle();
                    }}
                    className="btn-primary flex-1 rounded-full py-3 text-sm font-bold text-white transition active:scale-95"
                  >
                    👍 Continue
                  </button>
                  <button
                    type="button"
                    onClick={() => setModifying(true)}
                    className="flex-1 rounded-full border-2 border-espresso bg-white py-3 text-sm font-bold transition active:scale-95 active:bg-sand"
                  >
                    🎨 Modify
                  </button>
                </div>
              </>
            ) : (
              <div className="animate-fade-up flex flex-col gap-3">
                <div className="flex rounded-full bg-sand p-1 text-xs font-bold" role="tablist" aria-label="What to modify">
                  {(["image", "text"] as Mode[]).map((m) => (
                    <button
                      key={m}
                      role="tab"
                      aria-selected={mode === m}
                      onClick={() => setMode(m)}
                      className={`flex-1 rounded-full py-2 transition ${mode === m ? "bg-espresso text-cream" : "text-mocha"}`}
                    >
                      {m === "image" ? "🎨 The image" : "✏️ The text"}
                    </button>
                  ))}
                </div>
                {mode === "image" && library && library.length > 0 && (
                  <div>
                    <p className="text-sm font-bold">Use one of your photos</p>
                    <p className="mb-2 text-xs text-mocha">The photo is used as it is. The text is adjusted to match it.</p>
                    <div className="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1 pb-1">
                      {library.map((m) => (
                        <button
                          key={m.id}
                          type="button"
                          disabled={busy}
                          onClick={() => apply(`Use my photo "${m.id.replace(/^menu-/, "")}"`, m.id)}
                          aria-label={`Use photo ${m.id.replace(/^menu-/, "")}`}
                          className="relative h-20 w-16 shrink-0 overflow-hidden rounded-xl ring-2 ring-sand transition active:scale-95 disabled:opacity-40"
                        >
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src={imageSrc(m.url)} alt="" className="h-full w-full object-cover" />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                <p className="text-sm font-bold">{mode === "image" ? "Or describe a new image" : "How should the text change?"}</p>
                <div className="flex flex-wrap gap-2">
                  {CHIPS[mode].map((c) => (
                    <button
                      key={c}
                      type="button"
                      disabled={busy}
                      onClick={() => apply(c)}
                      className="rounded-full border border-sand bg-white px-3 py-2 text-xs font-semibold transition active:scale-95 disabled:opacity-40"
                    >
                      {c}
                    </button>
                  ))}
                </div>
                {USE_MOCKS && mode === "image" && (
                  <p className="rounded-xl bg-honey/25 px-3 py-2 text-xs">
                    Demo mode: describing a new image is only simulated with a colour tweak. Picking your own photo works.
                  </p>
                )}
                <textarea
                  value={instruction}
                  onChange={(e) => setInstruction(e.target.value)}
                  placeholder={mode === "image" ? "Or describe it yourself…" : "Or write what you want instead…"}
                  rows={2}
                  className="rounded-2xl border-2 border-sand bg-white p-3 text-sm outline-none focus:border-terracotta"
                />
                {error && <p className="text-sm text-red-700">{error}</p>}
                <div className="flex gap-2">
                  <button
                    onClick={() => setModifying(false)}
                    disabled={busy}
                    className="rounded-full px-4 py-3 text-sm font-bold text-mocha active:bg-sand disabled:opacity-40"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={() => apply(instruction)}
                    disabled={busy || !instruction.trim()}
                    className="btn-primary flex-1 rounded-full py-3 text-sm font-bold text-white transition active:scale-95 disabled:opacity-40"
                  >
                    {busy ? (mode === "image" ? "Redoing the image…" : "Rewriting…") : "Apply"}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
        {isLatest && !modifying && !selected && <p className="-mt-1 text-center text-[11px] text-mocha">Tip: double-tap the photo to continue with it</p>}
      </div>
    </article>
  );
}
