"""Owner photo library. Owner: P1 (Team B).

Files are served by GET /media/files/{name}. For Instagram the
same path must be reachable through PUBLIC_BASE_URL.
"""

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app import db
from app.config import get_config
from app.schemas import MediaItem

router = APIRouter(tags=["media"])
ALLOWED = {".jpg", ".jpeg", ".png", ".webp"}


def _item(row) -> MediaItem:
    return MediaItem(
        id=row["id"],
        filename=row["filename"],
        url=f"/media/files/{row['filename']}",
        uploaded_at=row["uploaded_at"],
        source=row["source"],
    )


@router.post("/media", response_model=list[MediaItem])
async def upload(
    files: list[UploadFile] = File(...),
    source: Literal["upload", "telegram", "generated"] = Form("upload"),
) -> list[MediaItem]:
    media_dir = get_config().media_path
    media_dir.mkdir(parents=True, exist_ok=True)
    saved: list[MediaItem] = []
    with db.connect() as conn:
        for f in files:
            ext = Path(f.filename or "").suffix.lower() or ".jpg"
            if ext not in ALLOWED:
                raise HTTPException(400, f"Dateityp {ext} wird nicht unterstützt.")
            media_id = uuid.uuid4().hex
            name = f"{media_id}{ext}"
            (media_dir / name).write_bytes(await f.read())
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                "INSERT INTO media (id, cafe_id, filename, source, uploaded_at) VALUES (?, ?, ?, ?, ?)",
                (media_id, db.CAFE_ID, name, source, now),
            )
            saved.append(MediaItem(id=media_id, filename=name, url=f"/media/files/{name}", uploaded_at=now, source=source))
    return saved


@router.get("/media", response_model=list[MediaItem])
def list_media() -> list[MediaItem]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM media WHERE cafe_id = ? ORDER BY uploaded_at DESC", (db.CAFE_ID,)
        ).fetchall()
    return [_item(r) for r in rows]


@router.get("/media/files/{name}")
def media_file(name: str) -> FileResponse:
    if Path(name).name != name:
        raise HTTPException(400, "Ungültiger Dateiname.")
    path = get_config().media_path / name
    if not path.is_file():
        raise HTTPException(404, "Datei nicht gefunden.")
    return FileResponse(path)
