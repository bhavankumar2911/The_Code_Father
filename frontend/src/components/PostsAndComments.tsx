"use client";

import { useEffect, useState } from "react";
import { getComments, getPosts, replyToComment } from "@/lib/api";
import type { Comment, Post } from "@/lib/types";

const STATUS: Record<Post["status"], { label: string; style: string }> = {
  scheduled: { label: "Scheduled", style: "bg-sand text-espresso" },
  publishing: { label: "Posting", style: "bg-sand text-espresso" },
  published: { label: "Posted", style: "bg-sage/20 text-sage" },
  failed: { label: "Failed", style: "bg-red-100 text-red-700" },
  dry_run: { label: "Test mode", style: "bg-sand text-mocha" },
};

function CommentRow({ comment }: { comment: Comment }) {
  const [c, setC] = useState(comment);
  const [text, setText] = useState(comment.drafted_reply ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function send() {
    setBusy(true);
    setError(null);
    try {
      setC(await replyToComment(c.id, text));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sending failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="animate-fade-up flex flex-col gap-3 rounded-[1.5rem] bg-white p-4 shadow-[0_0_0_1px_#eadfcc]">
      <div className="flex gap-3">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-sand text-sm font-bold uppercase">
          {c.author[0]}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold">
            @{c.author} <span className="text-xs font-normal capitalize text-mocha">· {c.platform}</span>
          </p>
          <p className="mt-1 rounded-2xl rounded-tl-sm bg-cream px-3 py-2 text-sm">{c.text}</p>
        </div>
      </div>
      {c.replied ? (
        <p className="animate-pop rounded-2xl bg-sage/15 p-3 text-sm">
          <span className="font-bold text-sage">✓ Replied: </span>
          {c.drafted_reply}
        </p>
      ) : (
        <>
          <label className="text-xs font-semibold uppercase tracking-wide text-mocha" htmlFor={`reply-${c.id}`}>
            Drafted reply (edit if you like)
          </label>
          <textarea
            id={`reply-${c.id}`}
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={3}
            className="rounded-2xl border border-sand bg-cream p-3 text-sm outline-none focus:border-terracotta"
          />
          <button
            onClick={send}
            disabled={busy || !text.trim()}
            className="btn-primary rounded-full px-5 py-3 text-sm font-bold text-white transition active:scale-95 disabled:opacity-40"
          >
            {busy ? "Sending…" : "Send"}
          </button>
          {error && <p className="text-sm text-red-700">{error}</p>}
        </>
      )}
    </li>
  );
}

export function PostsAndComments() {
  const [posts, setPosts] = useState<Post[] | null>(null);
  const [comments, setComments] = useState<Comment[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getPosts().then(setPosts).catch((e) => setError(e.message));
    getComments().then(setComments).catch((e) => setError(e.message));
  }, []);

  return (
    <div className="flex flex-col gap-8 px-5 pb-6">
      {error && <p className="text-sm text-red-700">{error}</p>}
      <section>
        <h2 className="mb-3 font-display text-xl font-semibold">Posts</h2>
        {posts === null ? (
          <div className="shimmer h-16 rounded-2xl" />
        ) : posts.length === 0 ? (
          <p className="rounded-2xl bg-sand/60 p-5 text-center text-sm text-mocha">🍰 Nothing posted yet. Pick an idea on the Today tab.</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {posts.map((p) => (
              <li key={p.id} className="animate-fade-up flex items-center gap-3 rounded-2xl bg-white p-3 shadow-[0_0_0_1px_#eadfcc]">
                <span
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white ${
                    p.platform === "instagram" ? "bg-gradient-to-br from-honey via-terracotta to-fuchsia-600" : "bg-blue-600"
                  }`}
                >
                  {p.platform === "instagram" ? "IG" : "FB"}
                </span>
                <span className="min-w-0 flex-1 text-sm">
                  <span className="block font-semibold capitalize">{p.platform}</span>
                  {p.error ? (
                    <span className="block truncate text-xs text-red-700">{p.error}</span>
                  ) : p.permalink ? (
                    <a href={p.permalink} className="text-xs text-terracotta underline" target="_blank" rel="noreferrer">
                      View post
                    </a>
                  ) : (
                    <span className="block text-xs text-mocha">Just now</span>
                  )}
                </span>
                <span className={`rounded-full px-3 py-1 text-xs font-bold ${STATUS[p.status].style}`}>{STATUS[p.status].label}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section>
        <h2 className="mb-3 font-display text-xl font-semibold">Comments</h2>
        {comments === null ? (
          <div className="shimmer h-24 rounded-2xl" />
        ) : comments.length === 0 ? (
          <p className="rounded-2xl bg-sand/60 p-4 text-sm text-mocha">No new comments.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {comments.map((c) => (
              <CommentRow key={c.id} comment={c} />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
