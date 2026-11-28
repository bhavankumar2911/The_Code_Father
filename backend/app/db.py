"""SQLite storage. Owner: P1.

Kept deliberately simple: one connection per call and JSON blobs for nested models.
Single café for now (cafe_id = 1), but every table keeps the column.
"""

import json
import sqlite3
from contextlib import contextmanager
from typing import Iterator

from app.config import get_config
from app.schemas import Settings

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


def to_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)
