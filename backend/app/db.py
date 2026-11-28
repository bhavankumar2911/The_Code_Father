"""SQLite storage. Owner: P1.

Kept deliberately simple: one connection per call and JSON blobs for nested models.
Single café for now (cafe_id = 1), but every table keeps the column.
"""

import json
import sqlite3
from contextlib import contextmanager
from typing import Iterator

from app.config import get_config
from app.schemas import ContextComponentResult, Post, Settings, Suggestion

CAFE_ID = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    cafe_id INTEGER PRIMARY KEY,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS media (
    id TEXT PRIMARY KEY,
    cafe_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    source TEXT NOT NULL,
    uploaded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS suggestion_batches (
    batch_id TEXT PRIMARY KEY,
    cafe_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS suggestions (
    id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS posts (
    id TEXT PRIMARY KEY,
    cafe_id INTEGER NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comments (
    id TEXT PRIMARY KEY,
    cafe_id INTEGER NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS context_cache (
    cafe_id INTEGER NOT NULL,
    source TEXT NOT NULL,
    date TEXT NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (cafe_id, source, date)
);
"""


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = get_config().database_file
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


def get_settings(cafe_id: int = CAFE_ID) -> Settings:
    with connect() as conn:
        row = conn.execute("SELECT data FROM settings WHERE cafe_id = ?", (cafe_id,)).fetchone()
    return Settings.model_validate_json(row["data"]) if row else Settings()


def save_settings(settings: Settings, cafe_id: int = CAFE_ID) -> Settings:
    with connect() as conn:
        conn.execute(
            "INSERT INTO settings (cafe_id, data) VALUES (?, ?) "
            "ON CONFLICT(cafe_id) DO UPDATE SET data = excluded.data",
            (cafe_id, settings.model_dump_json()),
        )
    return settings


def get_cached_context(source: str, day: str, cafe_id: int = CAFE_ID) -> ContextComponentResult | None:
    """Cached result of one context source for one day, or None. `day` is YYYY-MM-DD."""
    with connect() as conn:
        row = conn.execute(
            "SELECT data FROM context_cache WHERE cafe_id = ? AND source = ? AND date = ?",
            (cafe_id, source, day),
        ).fetchone()
    return ContextComponentResult.model_validate_json(row["data"]) if row else None


def cache_context(result: ContextComponentResult, day: str, cafe_id: int = CAFE_ID) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO context_cache (cafe_id, source, date, data) VALUES (?, ?, ?, ?)",
            (cafe_id, result.source, day, result.model_dump_json()),
        )


def get_suggestion(suggestion_id: str) -> Suggestion | None:
    with connect() as conn:
        row = conn.execute("SELECT data FROM suggestions WHERE id = ?", (suggestion_id,)).fetchone()
    return Suggestion.model_validate_json(row["data"]) if row else None


def save_post(post: Post, cafe_id: int = CAFE_ID) -> Post:
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO posts (id, cafe_id, data) VALUES (?, ?, ?)",
            (post.id, cafe_id, post.model_dump_json()),
        )
    return post


def get_post(post_id: str) -> Post | None:
    with connect() as conn:
        row = conn.execute("SELECT data FROM posts WHERE id = ?", (post_id,)).fetchone()
    return Post.model_validate_json(row["data"]) if row else None


def list_posts(cafe_id: int = CAFE_ID) -> list[Post]:
    with connect() as conn:
        rows = conn.execute("SELECT data FROM posts WHERE cafe_id = ?", (cafe_id,)).fetchall()
    return [Post.model_validate_json(r["data"]) for r in rows]


def to_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)
