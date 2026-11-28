"use client";

import { useEffect, useState } from "react";
import { createPosts, getSuggestions, reviseSuggestion, USE_MOCKS } from "@/lib/api";
import type { Platform, Post, Suggestion } from "@/lib/types";
import { SuggestionCard } from "./SuggestionCard";

export function SuggestionsBoard() {
  // One entry per suggestion; each entry holds its versions, oldest first.
  const [chains, setChains] = useState<Suggestion[][] | null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [platforms, setPlatforms] = useState<Set<Platform>>(new Set(["instagram", "facebook"]));
  const [posting, setPosting] = useState(false);
  const [result, setResult] = useState<Post[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getSuggestions()
      .then((b) => setChains(b.suggestions.map((s) => [s])))
      .catch((e) => setError(e.message));
  }, []);

  function toggle<T>(set: Set<T>, value: T): Set<T> {
    const next = new Set(set);
    if (next.has(value)) next.delete(value);
    else next.add(value);
    return next;
  }

  async function revise(i: number, instruction: string) {
    if (!chains) return;
    const latest = chains[i][chains[i].length - 1];
    const revised = await reviseSuggestion(latest.id, instruction);
    setChains((prev) => prev && prev.map((c, j) => (j === i ? [...c, revised] : c)));
  }

  async function post() {
    if (!chains) return;
    setPosting(true);
    setError(null);
    try {
      const ids = [...selected].map((i) => chains[i][chains[i].length - 1].id);
      setResult(await createPosts(ids, [...platforms]));
      setSelected(new Set());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Posten fehlgeschlagen.");
    } finally {
      setPosting(false);
    }
  }

  if (error && !chains) return <p className="p-4 text-red-600">{error}</p>;
  if (!chains) return <p className="p-4">Vorschläge werden geladen…</p>;

  return (
    <div className="flex flex-col gap-4 pb-28">
      {USE_MOCKS && <p className="px-4 text-xs text-amber-700">Mock-Daten: das Backend ist nicht verbunden.</p>}
      <div className="flex snap-x gap-4 overflow-x-auto px-4 pb-2">
        {chains.map((versions, i) => (
          <SuggestionCard
            key={versions[0].id}
            versions={versions}
            selected={selected.has(i)}
            onToggle={() => setSelected((s) => toggle(s, i))}
            onRevise={(instruction) => revise(i, instruction)}
          />
        ))}
      </div>

      {result && (
        <ul className="px-4 text-sm">
          {result.map((p) => (
            <li key={p.id}>
              {p.platform}: {p.status === "dry_run" ? "Testmodus, nicht wirklich gepostet" : p.status}
              {p.error && ` (${p.error})`}
            </li>
          ))}
        </ul>
      )}
      {error && <p className="px-4 text-sm text-red-600">{error}</p>}

      <footer className="fixed inset-x-0 bottom-0 flex flex-wrap items-center gap-4 border-t border-neutral-200 bg-white p-4">
        {(["instagram", "facebook"] as Platform[]).map((p) => (
          <label key={p} className="flex items-center gap-1 text-sm capitalize">
            <input type="checkbox" checked={platforms.has(p)} onChange={() => setPlatforms((s) => toggle(s, p))} />
            {p}
          </label>
        ))}
        <button
          onClick={post}
          disabled={posting || selected.size === 0 || platforms.size === 0}
          className="ml-auto rounded bg-black px-4 py-2 text-sm font-medium text-white disabled:opacity-40"
        >
          {posting ? "Wird gepostet…" : `Jetzt posten (${selected.size})`}
        </button>
      </footer>
    </div>
  );
}
