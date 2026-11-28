"use client";

import { useEffect, useState } from "react";
import { getComments, getPosts, replyToComment } from "@/lib/api";
import type { Comment, Post } from "@/lib/types";

const STATUS_LABEL: Record<Post["status"], string> = {
  scheduled: "Geplant",
  publishing: "Wird gepostet",
  published: "Gepostet",
  failed: "Fehlgeschlagen",
  dry_run: "Testmodus",
};

function CommentRow({ comment }: { comment: Comment }) {
  const [c, setC] = useState(comment);
  const [text, setText] = useState(comment.drafted_reply ?? "");
  const [error, setError] = useState<string | null>(null);

  async function send() {
    try {
      setC(await replyToComment(c.id, text));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Senden fehlgeschlagen.");
    }
  }

  return (
    <li className="flex flex-col gap-2 rounded border border-neutral-200 p-3">
      <p className="text-sm">
        <span className="font-medium">@{c.author}</span> ({c.platform}): {c.text}
      </p>
      {c.replied ? (
        <p className="text-sm text-green-700">Beantwortet: {c.drafted_reply}</p>
      ) : (
        <>
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={2} className="rounded border p-2 text-sm" />
          <button onClick={send} disabled={!text.trim()} className="self-start rounded bg-black px-3 py-1.5 text-sm text-white disabled:opacity-40">
            Senden
          </button>
          {error && <p className="text-sm text-red-600">{error}</p>}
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
    <div className="flex max-w-2xl flex-col gap-8 p-4">
      {error && <p className="text-sm text-red-600">{error}</p>}
      <section>
        <h2 className="mb-2 font-semibold">Beiträge</h2>
        {posts === null ? (
          <p className="text-sm">Wird geladen…</p>
        ) : posts.length === 0 ? (
          <p className="text-sm text-neutral-600">Noch nichts gepostet.</p>
        ) : (
          <ul className="flex flex-col gap-1 text-sm">
            {posts.map((p) => (
              <li key={p.id}>
                {p.platform} · {STATUS_LABEL[p.status]}
                {p.permalink && (
                  <a href={p.permalink} className="ml-2 underline" target="_blank" rel="noreferrer">
                    ansehen
                  </a>
                )}
                {p.error && <span className="ml-2 text-red-600">{p.error}</span>}
              </li>
            ))}
          </ul>
        )}
      </section>
      <section>
        <h2 className="mb-2 font-semibold">Kommentare</h2>
        {comments === null ? (
          <p className="text-sm">Wird geladen…</p>
        ) : comments.length === 0 ? (
          <p className="text-sm text-neutral-600">Keine neuen Kommentare.</p>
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
