"""Seed the demo photo library and map photos to menu items. Owner: P2 (Team A).

Run:  cd backend && python scripts/seed_photos.py      (also called by scripts/reset_demo.sh)

Reads data/synthetic/photos.json and, for every photo marked usable:
- copies data/synthetic/photos/<file> to MEDIA_DIR as menu-<menu_item_id>.jpg,
- inserts a row into the `media` table (id = menu-<menu_item_id>, source = "upload"),
  so it shows up in GET /media and is served by GET /media/files/<name>,
- inserts (menu_item_id -> media_id, publishable) into the `menu_photos` table.
  publishable mirrors photos.json (team-confirmed rights). Nothing in app/ reads it yet;
  it is there so the publisher (P6) can check it.

These are the synthetic café's product photos: the synthetic menu items were created from them,
so P4 may use them as owner photos of Café Morgenrot. For a real café, replace them with the
owner's photos.

Idempotent: running it twice replaces the same rows. Photos marked "usable": false
(e.g. watermarked) are skipped and removed from the DB if an earlier run added them.

`menu_photos` is created here because it is only demo seed data. If P1 adopts it,
move the CREATE TABLE into app/db.py and delete it from this file.
"""

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402
from app.config import SYNTHETIC_DIR, get_config  # noqa: E402

MENU_PHOTOS_SCHEMA = """
CREATE TABLE IF NOT EXISTS menu_photos (
    cafe_id INTEGER NOT NULL,
    menu_item_id TEXT NOT NULL,
    media_id TEXT NOT NULL,
    description TEXT NOT NULL,
    publishable INTEGER NOT NULL,  -- 0 = rights unknown / not the café's photo: never post for real
    PRIMARY KEY (cafe_id, menu_item_id, media_id)
);
"""


def media_id_for(menu_item_id: str) -> str:
    return f"menu-{menu_item_id}"


def seed() -> tuple[int, int]:
    doc = json.loads((SYNTHETIC_DIR / "photos.json").read_text(encoding="utf-8"))
    menu_ids = {i["id"] for i in json.loads((SYNTHETIC_DIR / "menu.json").read_text(encoding="utf-8"))["items"]}
    media_dir = get_config().media_path
    media_dir.mkdir(parents=True, exist_ok=True)
    db.init_db()

    seeded = skipped = 0
    now = datetime.now(timezone.utc).isoformat()
    with db.connect() as conn:
        conn.executescript(MENU_PHOTOS_SCHEMA)
        for p in doc["photos"]:
            item = p["menu_item_id"]
            if item not in menu_ids:
                raise SystemExit(f"photos.json maps {p['file']} to unknown menu item {item!r}")
            media_id = media_id_for(item)
            filename = f"{media_id}{Path(p['file']).suffix}"
            if not p.get("usable", True):
                conn.execute("DELETE FROM menu_photos WHERE media_id = ?", (media_id,))
                conn.execute("DELETE FROM media WHERE id = ?", (media_id,))
                (media_dir / filename).unlink(missing_ok=True)
                skipped += 1
                continue
            shutil.copyfile(SYNTHETIC_DIR / "photos" / p["file"], media_dir / filename)
            conn.execute(
                "INSERT OR REPLACE INTO media (id, cafe_id, filename, source, uploaded_at) VALUES (?, ?, ?, ?, ?)",
                (media_id, db.CAFE_ID, filename, "upload", now),
            )
            conn.execute(
                "INSERT OR REPLACE INTO menu_photos (cafe_id, menu_item_id, media_id, description, publishable) "
                "VALUES (?, ?, ?, ?, ?)",
                (db.CAFE_ID, item, media_id, p["description"], int(p.get("publishable", False))),
            )
            seeded += 1
    return seeded, skipped


if __name__ == "__main__":
    seeded, skipped = seed()
    print(f"Seeded {seeded} menu photos into {get_config().database_file}, skipped {skipped} not usable.")
