"""Meta Graph API: publish to Instagram + Facebook, comments. Owner: P6 (Team C).

DRY_RUN (default) logs the exact payload and returns a fake id, so the whole flow
can be demoed without tokens. Real publishing (Phase 2):
- Instagram: POST /{ig-user-id}/media (image_url, caption) -> POST /{ig-user-id}/media_publish (creation_id)
- Facebook:  POST /{page-id}/photos (url, caption)
image_url must be public: PUBLIC_BASE_URL + /media/files/<name>.
"""

import logging
import uuid
from dataclasses import dataclass

from app.config import get_config
from app.schemas import Platform, Suggestion

log = logging.getLogger("meta")


@dataclass
class PublishResult:
    meta_post_id: str
    permalink: str | None
    dry_run: bool


def build_caption(s: Suggestion) -> str:
    return f"{s.caption_de}\n\n{' '.join(s.hashtags)}".strip()


def public_image_url(s: Suggestion) -> str:
    return f"{get_config().public_base_url.rstrip('/')}{s.image_url}"


async def publish(s: Suggestion, platform: Platform) -> PublishResult:
    cfg = get_config()
    payload = {"platform": platform, "image_url": public_image_url(s), "caption": build_caption(s)}
    if cfg.meta_dry_run:
        log.info("DRY_RUN publish %s", payload)
        return PublishResult(meta_post_id=f"dryrun-{uuid.uuid4().hex[:8]}", permalink=None, dry_run=True)
    raise NotImplementedError("Real Meta publishing is built in Phase 2 (P6). Set META_DRY_RUN=true.")
