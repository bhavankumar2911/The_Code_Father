"use client";

import { useEffect, useRef, useState } from "react";
import { createPosts, getSuggestions, imageSrc, imageStyle, reviseSuggestion, USE_MOCKS } from "@/lib/api";
import type { Platform, Post, Suggestion } from "@/lib/types";
import { Celebration } from "./Celebration";
import { ConfirmPost } from "./ConfirmPost";
import { SuggestionCard } from "./SuggestionCard";

function toggle<T>(set: Set<T>, value: T): Set<T> {
  const next = new Set(set);
  if (next.has(value)) next.delete(value);
  else next.add(value);
  return next;
}

const latest = (chain: Suggestion[]) => chain[chain.length - 1];

export function SuggestionsBoard() {
  // One entry per suggestion; each entry holds its versions, oldest first.
  const [chains, setChains] = useState<Suggestion[][] | null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [platforms, setPlatforms] = useState<Set<Platform>>(new Set(["instagram", "facebook"]));
  const [active, setActive] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const [posting, setPosting] = useState(false);
  const [result, setResult] = useState<Post[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getSuggestions()
      .then((b) => setChains(b.suggestions.map((s) => [s])))
      .catch((e) => setError(e.message));
  }, []);

  function onScroll() {
    const el = scroller.current;
    if (!el || !el.firstElementChild) return;
    const card = el.firstElementChild as HTMLElement;
    const step = card.offsetWidth + 16;
    setActive(Math.max(0, Math.min(Math.round(el.scrollLeft / step), (chains?.length ?? 1) - 1)));
  }

  function goTo(i: number) {
    const el = scroller.current;
    if (!el || !el.firstElementChild) return;
    const card = el.firstElementChild as HTMLElement;
    el.scrollTo({ left: i * (card.offsetWidth + 16), behavior: "smooth" });
  }

  // The owner asked for a change: the new version is appended to that suggestion's version list.
  async function revise(i: number, instruction: string, regenerateImage: boolean, photoId?: string) {
    if (!chains) return;
    const revised = await reviseSuggestion(latest(chains[i]).id, instruction, regenerateImage, photoId);
    setChains((prev) => prev && prev.map((c, j) => (j === i ? [...c, revised] : c)));
  }

  async function post() {
    if (!chains) return;
    setPosting(true);
    setError(null);
    try {
      const ids = [...selected].map((i) => latest(chains[i]).id);
      setResult(await createPosts(ids, [...platforms]));
      setSelected(new Set());
      setConfirming(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Posting failed.");
    } finally {
      setPosting(false);
    }
  }

  if (error && !chains) return <p className="px-5 text-red-700">{error}</p>;
  if (!chains)
    return (
      <div className="flex gap-4 overflow-hidden px-[8%]">
        {[0, 1].map((i) => (
          <div key={i} className="shimmer h-[34rem] w-[84%] shrink-0 rounded-[1.75rem]" />
        ))}
      </div>
    );

  const allSelected = selected.size === chains.length;

  return (
    <div className="flex flex-col gap-4 pb-32">
      <div className="flex items-center justify-between px-5">
        <p className="text-sm font-semibold">
          {chains.length} ideas ready <span className="font-normal text-mocha">· swipe to browse</span>
        </p>
        <button
          onClick={() => setSelected(allSelected ? new Set() : new Set(chains.map((_, i) => i)))}
          className="rounded-full bg-sand px-3 py-1.5 text-xs font-bold active:scale-95"
        >
          {allSelected ? "Clear" : "Select all"}
        </button>
      </div>

      <div
        ref={scroller}
        onScroll={onScroll}
        className="no-scrollbar flex snap-x snap-mandatory gap-4 overflow-x-auto scroll-px-[8%] px-[8%] py-2"
      >
        {chains.map((versions, i) => (
          <SuggestionCard
            key={versions[0].id}
            versions={versions}
            selected={selected.has(i)}
            active={i === active}
            onToggle={() => setSelected((s) => toggle(s, i))}
            onRevise={(instruction, regenerateImage, photoId) => revise(i, instruction, regenerateImage, photoId)}
          />
        ))}
      </div>

      <div className="flex justify-center gap-2" role="tablist" aria-label="Suggestions">
        {chains.map((v, i) => (
          <button
            key={v[0].id}
            role="tab"
            aria-selected={i === active}
            aria-label={`Go to suggestion ${i + 1}`}
            onClick={() => goTo(i)}
            className={`h-2 rounded-full transition-all ${i === active ? "w-6 bg-terracotta" : "w-2 bg-mocha/30"}`}
          />
        ))}
      </div>

      {USE_MOCKS && (
        <p className="mx-5 rounded-xl bg-sand px-3 py-2 text-xs text-mocha">
          Demo mode: sample data, the backend is not connected.
        </p>
      )}
      {error && <p className="mx-5 text-sm text-red-700">{error}</p>}

      <div className="fixed inset-x-0 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-20 mx-auto max-w-md px-3">
        <div className="flex items-center gap-2 rounded-full bg-roast p-2 pl-3 text-cream shadow-[0_12px_30px_-8px_rgba(38,24,15,0.7)]">
          <div className="flex -space-x-2">
            {selected.size === 0 ? (
              <span className="text-xs text-cream/60">Nothing selected</span>
            ) : (
              [...selected].slice(0, 3).map((i) => (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  key={i}
                  src={imageSrc(latest(chains[i]).image_url)}
                  style={imageStyle(latest(chains[i]).image_url)}
                  alt=""
                  className="animate-pop h-8 w-8 rounded-full border-2 border-roast object-cover"
                />
              ))
            )}
          </div>
          <div className="ml-auto flex gap-1">
            {(["instagram", "facebook"] as Platform[]).map((p) => {
              const on = platforms.has(p);
              return (
                <button
                  key={p}
                  type="button"
                  aria-pressed={on}
                  aria-label={p}
                  onClick={() => setPlatforms((s) => toggle(s, p))}
                  className={`h-9 rounded-full px-3 text-xs font-bold transition active:scale-95 ${
                    on ? "bg-cream text-roast" : "bg-cream/10 text-cream/60"
                  }`}
                >
                  {p === "instagram" ? "IG" : "FB"}
                </button>
              );
            })}
          </div>
          <button
            onClick={() => setConfirming(true)}
            disabled={posting || selected.size === 0 || platforms.size === 0}
            className="btn-primary rounded-full px-5 py-2.5 text-sm font-bold text-white transition active:scale-95 disabled:opacity-40 disabled:shadow-none"
          >
            {selected.size ? `Post ${selected.size}` : "Post"}
          </button>
        </div>
      </div>

      {confirming && (
        <ConfirmPost
          items={[...selected].sort().map((i) => latest(chains[i]))}
          platforms={[...platforms]}
          posting={posting}
          onConfirm={post}
          onCancel={() => setConfirming(false)}
        />
      )}
      {result && <Celebration posts={result} onClose={() => setResult(null)} />}
    </div>
  );
}
