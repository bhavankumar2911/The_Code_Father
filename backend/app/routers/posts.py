"""/posts: publish selected suggestions to Instagram/Facebook. Owner: P6 (Team C).

Each selected suggestion becomes its own post on each selected platform.
Scheduling (schedule_at) is answered with 501 until the scheduler job exists (Phase 2),
so nothing is shown as "scheduled" that will never be published.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app import db
from app.integrations import meta
from app.routers.suggestions import _load_suggestion
from app.schemas import CreatePostsRequest, Post

router = APIRouter(tags=["posts"])


def _save(post: Post) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO posts (id, cafe_id, data) VALUES (?, ?, ?)",
            (post.id, db.CAFE_ID, post.model_dump_json()),
        )


@router.post("/posts", response_model=list[Post])
async def create_posts(req: CreatePostsRequest) -> list[Post]:
    if req.schedule_at is not None:
        raise HTTPException(501, "Geplante Posts kommen in Phase 2. Bitte jetzt posten.")
    suggestions = [_load_suggestion(sid) for sid in req.suggestion_ids]
    posts: list[Post] = []
    for s in suggestions:
        for platform in req.platforms:
            post = Post(id=uuid.uuid4().hex, suggestion_id=s.id, platform=platform, status="publishing")
            try:
                result = await meta.publish(s, platform)
                post = post.model_copy(
                    update={
                        "status": "dry_run" if result.dry_run else "published",
                        "meta_post_id": result.meta_post_id,
                        "permalink": result.permalink,
                        "published_at": datetime.now(timezone.utc),
                    }
                )
            except Exception as e:
                post = post.model_copy(update={"status": "failed", "error": str(e)})
            _save(post)
            posts.append(post)
    return posts


@router.get("/posts", response_model=list[Post])
def list_posts() -> list[Post]:
    with db.connect() as conn:
        rows = conn.execute("SELECT data FROM posts WHERE cafe_id = ?", (db.CAFE_ID,)).fetchall()
    posts = [Post.model_validate_json(r["data"]) for r in rows]
    return sorted(posts, key=lambda p: p.published_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
