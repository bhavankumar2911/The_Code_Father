"use client";

import Link from "next/link";
import type { Post } from "@/lib/types";

const COLORS = ["#d4553a", "#f2b45a", "#5f8a5a", "#3b2a20", "#e9c9a0"];
const PIECES = Array.from({ length: 24 }, (_, i) => {
  const angle = (i / 24) * Math.PI * 2;
  const dist = 120 + (i % 4) * 40;
  return {
    dx: Math.round(Math.cos(angle) * dist),
    dy: Math.round(Math.sin(angle) * dist) - 40,
    rot: (i % 2 ? 1 : -1) * (180 + i * 20),
    color: COLORS[i % COLORS.length],
    delay: (i % 6) * 0.04,
  };
});

export function Celebration({ posts, onClose }: { posts: Post[]; onClose: () => void }) {
  const dry = posts.every((p) => p.status === "dry_run");
  return (
    <div className="animate-fade-in fixed inset-0 z-50 mx-auto flex max-w-md items-center justify-center bg-roast/70 p-6 backdrop-blur-sm">
      <div className="animate-pop relative w-full overflow-visible rounded-[2rem] bg-cream p-6 text-center shadow-2xl">
        <div className="pointer-events-none absolute left-1/2 top-16" aria-hidden>
          {PIECES.map((p, i) => (
            <span
              key={i}
              className="animate-confetti absolute h-2.5 w-1.5 rounded-sm"
              style={
                {
                  background: p.color,
                  animationDelay: `${p.delay}s`,
                  "--dx": `${p.dx}px`,
                  "--dy": `${p.dy}px`,
                  "--rot": `${p.rot}deg`,
                } as React.CSSProperties
              }
            />
          ))}
        </div>
        <div className="mx-auto mb-4 flex h-20 w-20 items-center justify-center rounded-full bg-sage text-white">
          <svg className="h-10 w-10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
            <path d="M5 12.5l4.5 4.5L19 7.5" />
          </svg>
        </div>
        <h2 className="font-display text-2xl font-semibold">{dry ? "Test post sent!" : "Posted!"}</h2>
        <p className="mt-1 text-sm text-mocha">
          {posts.length} post{posts.length > 1 ? "s" : ""} {dry ? "queued in test mode. Nothing was published." : "are on their way."}
        </p>
        <div className="mt-4 flex flex-wrap justify-center gap-2">
          {posts.map((p) => (
            <span key={p.id} className="rounded-full bg-white px-3 py-1 text-xs font-semibold capitalize ring-1 ring-sand">
              {p.platform}
            </span>
          ))}
        </div>
        <div className="mt-6 flex flex-col gap-2">
          <Link href="/beitraege" className="btn-primary rounded-full py-3 text-sm font-bold text-white">
            View posts
          </Link>
          <button onClick={onClose} className="rounded-full py-2.5 text-sm font-semibold text-mocha">
            Keep browsing
          </button>
        </div>
      </div>
    </div>
  );
}
