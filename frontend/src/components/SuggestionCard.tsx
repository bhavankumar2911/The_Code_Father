"use client";

import { useState } from "react";
import type { Suggestion } from "@/lib/types";
import { PostImage } from "./PostImage";

const IMAGE_SOURCE_LABEL: Record<Suggestion["image_source"], string> = {
  owner_photo: "Dein Foto",
  owner_photo_ai_edited: "Dein Foto, bearbeitet",
  ai_generated: "KI-Bild",
};

interface Props {
  versions: Suggestion[];
  selected: boolean;
  onToggle: () => void;
  onRevise: (instruction: string) => Promise<void>;
}

export function SuggestionCard({ versions, selected, onToggle, onRevise }: Props) {
  const [shown, setShown] = useState(versions.length - 1);
  const [instruction, setInstruction] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const index = Math.min(shown, versions.length - 1);
  const s = versions[index];
  const isLatest = index === versions.length - 1;

  async function submit() {
    if (!instruction.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await onRevise(instruction.trim());
      setInstruction("");
      setShown(Number.MAX_SAFE_INTEGER);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Überarbeiten fehlgeschlagen.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <article
      className={`flex max-h-[80vh] w-80 shrink-0 snap-center flex-col overflow-y-auto rounded-xl border bg-white ${
        selected ? "border-black ring-2 ring-black" : "border-neutral-200"
      }`}
    >
      <PostImage url={s.image_url} alt={s.idea} />
      <div className="flex flex-col gap-3 p-4">
        <label className="flex items-center gap-2 text-sm font-medium">
          <input type="checkbox" checked={selected} onChange={onToggle} disabled={!isLatest} />
          Auswählen
        </label>
        <h2 className="font-semibold">{s.idea}</h2>
        <p className="whitespace-pre-line text-sm">{s.caption_de}</p>
        <p className="text-sm text-blue-700">{s.hashtags.join(" ")}</p>
        <p className="text-xs text-neutral-500">
          Empfohlen: {s.recommended_time.slice(0, 5)} Uhr · {IMAGE_SOURCE_LABEL[s.image_source]} · Version {s.version}
        </p>
        <details className="text-sm">
          <summary className="cursor-pointer">Warum heute?</summary>
          <p className="mt-1 text-neutral-700">{s.rationale}</p>
        </details>

        {versions.length > 1 && (
          <div className="flex gap-2 text-xs">
            <button disabled={index === 0} onClick={() => setShown(index - 1)} className="underline disabled:opacity-40">
              Vorherige Version
            </button>
            <button disabled={isLatest} onClick={() => setShown(index + 1)} className="underline disabled:opacity-40">
              Nächste Version
            </button>
          </div>
        )}

        {isLatest && (
          <div className="flex flex-col gap-2">
            <textarea
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              placeholder="Was soll ich ändern? z. B. kürzer, erwähne die vegane Option"
              rows={2}
              className="rounded border border-neutral-300 p-2 text-sm"
            />
            <button
              onClick={submit}
              disabled={busy || !instruction.trim()}
              className="rounded bg-neutral-900 px-3 py-1.5 text-sm text-white disabled:opacity-40"
            >
              {busy ? "Wird überarbeitet…" : "Überarbeiten"}
            </button>
            {error && <p className="text-sm text-red-600">{error}</p>}
          </div>
        )}
      </div>
    </article>
  );
}
