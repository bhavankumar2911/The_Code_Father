"""Meta Graph API: publish to Instagram + Facebook, comments. Owner: P6 (Team C).

DRY_RUN (default) logs the exact payload and returns a fake id, so the whole flow
can be demoed without tokens. With META_DRY_RUN=false the real calls run:
- Instagram: POST /{ig-user-id}/media (image_url, caption) -> POST /{ig-user-id}/media_publish (creation_id)
- Facebook:  POST /{page-id}/photos (url, caption)
- Comments:  IG GET /{media-id}/comments, reply POST /{comment-id}/replies
             FB GET /{post-id}/comments,  reply POST /{comment-id}/comments
image_url must be public: PUBLIC_BASE_URL + /media/files/<name>.
The access token is sent as a request parameter and is never logged or put in an error text.
"""

import asyncio
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

from app.config import Config, get_config
from app.schemas import Comment, Platform, Suggestion

log = logging.getLogger("meta")
logging.getLogger("httpx").setLevel(logging.WARNING)  # request URLs contain the access token

GRAPH_HOST = "https://graph.facebook.com"
HTTP_TIMEOUT = 30.0
CONTAINER_POLLS = 10
CONTAINER_POLL_SECONDS = 2.0


class MetaError(Exception):
    """A Graph API call failed. The message is safe to show: it never contains the token."""


@dataclass
class PublishResult:
    meta_post_id: str
    permalink: str | None
    dry_run: bool


def build_caption(s: Suggestion) -> str:
    return f"{s.caption_de}\n\n{' '.join(s.hashtags)}".strip()


def public_image_url(s: Suggestion) -> str:
    return f"{get_config().public_base_url.rstrip('/')}{s.image_url}"


def _require_real_config(cfg: Config, platform: Platform) -> None:
    missing = [
        name
        for name, value in (
            ("META_GRAPH_VERSION", cfg.meta_graph_version),
            ("META_PAGE_ACCESS_TOKEN", cfg.meta_page_access_token),
            ("PUBLIC_BASE_URL", cfg.public_base_url),
            ("META_PAGE_ID" if platform == "facebook" else "META_IG_USER_ID",
             cfg.meta_page_id if platform == "facebook" else cfg.meta_ig_user_id),
        )
        if not value
    ]
    if missing:
        raise MetaError(f"Meta ist nicht eingerichtet. Es fehlt in .env: {', '.join(missing)}")


async def _graph(
    client: httpx.AsyncClient, cfg: Config, method: str, path: str, params: dict | None = None
) -> dict:
    """One Graph API call. Raises MetaError with Meta's own message on failure."""
    url = f"{GRAPH_HOST}/{cfg.meta_graph_version}/{path.lstrip('/')}"
    sent = {**(params or {}), "access_token": cfg.meta_page_access_token}
    try:
        response = await client.request(method, url, params=sent if method == "GET" else None,
                                        data=sent if method != "GET" else None)
    except httpx.HTTPError as e:
        raise MetaError(f"Meta nicht erreichbar: {type(e).__name__}") from e
    try:
        body = response.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        body = {}
    if response.status_code >= 400 or "error" in body:
        err = body.get("error", {})
        message = err.get("message") or f"HTTP {response.status_code}"
        log.warning("Graph call %s %s failed: %s", method, path, message)
        raise MetaError(f"Meta-Fehler: {message}")
    return body


def _id(body: dict) -> str:
    """The id Meta returned, or a MetaError that says what came back."""
    value = body.get("id")
    if not value:
        raise MetaError("Meta hat keine ID zurückgegeben.")
    return str(value)


async def _publish_instagram(client: httpx.AsyncClient, cfg: Config, s: Suggestion) -> PublishResult:
    container = await _graph(
        client, cfg, "POST", f"{cfg.meta_ig_user_id}/media",
        {"image_url": public_image_url(s), "caption": build_caption(s)},
    )
    creation_id = _id(container)
    for _ in range(CONTAINER_POLLS):
        status = await _graph(client, cfg, "GET", creation_id, {"fields": "status_code"})
        code = status.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise MetaError(f"Instagram konnte das Bild nicht verarbeiten (Status {code}).")
        await asyncio.sleep(CONTAINER_POLL_SECONDS)
    else:
        raise MetaError("Instagram hat das Bild nicht rechtzeitig verarbeitet.")
    published = await _graph(client, cfg, "POST", f"{cfg.meta_ig_user_id}/media_publish",
                             {"creation_id": creation_id})
    media_id = _id(published)
    permalink = None
    try:
        permalink = (await _graph(client, cfg, "GET", media_id, {"fields": "permalink"})).get("permalink")
    except MetaError:
        log.info("Published %s but could not read the permalink", media_id)
    return PublishResult(meta_post_id=media_id, permalink=permalink, dry_run=False)


async def _publish_facebook(client: httpx.AsyncClient, cfg: Config, s: Suggestion) -> PublishResult:
    photo = await _graph(
        client, cfg, "POST", f"{cfg.meta_page_id}/photos",
        {"url": public_image_url(s), "caption": build_caption(s)},
    )
    post_id = photo.get("post_id") or _id(photo)
    permalink = None
    try:
        permalink = (await _graph(client, cfg, "GET", post_id, {"fields": "permalink_url"})).get("permalink_url")
    except MetaError:
        log.info("Published %s but could not read the permalink", post_id)
    return PublishResult(meta_post_id=post_id, permalink=permalink, dry_run=False)


async def publish(s: Suggestion, platform: Platform) -> PublishResult:
    cfg = get_config()
    if cfg.meta_dry_run:
        payload = {"platform": platform, "image_url": public_image_url(s), "caption": build_caption(s)}
        log.info("DRY_RUN publish %s", payload)
        return PublishResult(meta_post_id=f"dryrun-{uuid.uuid4().hex[:8]}", permalink=None, dry_run=True)
    _require_real_config(cfg, platform)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        if platform == "instagram":
            return await _publish_instagram(client, cfg, s)
        return await _publish_facebook(client, cfg, s)


async def fetch_comments(meta_post_id: str, platform: Platform, post_id: str) -> list[Comment]:
    """Recent comments on one published post. `post_id` is our own Post.id."""
    cfg = get_config()
    _require_real_config(cfg, platform)
    if platform == "instagram":
        fields, author_key, text_key, time_key = "id,text,username,timestamp", "username", "text", "timestamp"
    else:
        fields, author_key, text_key, time_key = "id,message,from,created_time", "from", "message", "created_time"
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        body = await _graph(client, cfg, "GET", f"{meta_post_id}/comments", {"fields": fields})
    comments = []
    for raw in body.get("data", []):
        author = raw.get(author_key, "")
        if isinstance(author, dict):
            author = author.get("name", "")
        created = datetime.fromisoformat(raw[time_key].replace("Z", "+00:00")) if raw.get(time_key) \
            else datetime.now(timezone.utc)
        comments.append(Comment(id=raw["id"], platform=platform, post_id=post_id, author=author or "unbekannt",
                                text=raw.get(text_key, ""), created_at=created))
    return comments


async def reply_to_comment(comment_id: str, platform: Platform, text: str) -> str:
    """Send a reply and return the new reply's id."""
    cfg = get_config()
    _require_real_config(cfg, platform)
    path = f"{comment_id}/replies" if platform == "instagram" else f"{comment_id}/comments"
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        body = await _graph(client, cfg, "POST", path, {"message": text})
    return _id(body)
