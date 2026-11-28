"use client";

import { imageSrc, imageStyle } from "@/lib/api";
import type { Platform, Suggestion } from "@/lib/types";

const PLATFORM_LABEL: Record<Platform, string> = { instagram: "Instagram", facebook: "Facebook" };

interface Props {
  items: Suggestion[];
  platforms: Platform[];
  posting: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmPost({ items, platforms, posting, onConfirm, onCancel }: Props) {
  const where = platforms.map((p) => PLATFORM_LABEL[p]).join(" and ");
  return (
    <div className="fixed inset-0 z-50 mx-auto flex max-w-md flex-col justify-end">
      <button aria-label="Cancel" onClick={posting ? undefined : onCancel} className="animate-fade-in absolute inset-0 bg-roast/70 backdrop-blur-sm" />
      <div role="alertdialog" aria-label="Confirm posting" className="animate-sheet relative rounded-t-[2rem] bg-cream p-5 pb-8 shadow-2xl">
        <div className="mx-auto mb-4 h-1.5 w-12 rounded-full bg-sand" />
        <h2 className="font-display text-2xl font-semibold leading-snug">Post to {where}?</h2>
        <p className="mt-1 text-sm text-mocha">
          This will publish {items.length} post{items.length > 1 ? "s" : ""} publicly. Please check them once more.
        </p>

        <ul className="no-scrollbar my-4 flex max-h-64 flex-col gap-2.5 overflow-y-auto">
          {items.map((s) => (
            <li key={s.id} className="flex gap-3 rounded-2xl bg-white p-2.5 ring-1 ring-sand">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={imageSrc(s.image_url)} style={imageStyle(s.image_url)} alt="" className="h-16 w-16 shrink-0 rounded-xl object-cover" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold">{s.idea}</p>
                <p className="line-clamp-2 text-xs text-mocha">{s.caption_de}</p>
              </div>
            </li>
          ))}
        </ul>

        <div className="flex flex-col gap-2">
          <button
            onClick={onConfirm}
            disabled={posting}
            className="btn-primary rounded-full py-3.5 text-sm font-bold text-white transition active:scale-[0.98] disabled:opacity-60"
          >
            {posting ? "Posting…" : `Yes, post to ${where}`}
          </button>
          <button
            onClick={onCancel}
            disabled={posting}
            className="rounded-full border-2 border-espresso py-3 text-sm font-bold transition active:scale-[0.98] active:bg-sand disabled:opacity-40"
          >
            No, go back
          </button>
        </div>
      </div>
    </div>
  );
}
