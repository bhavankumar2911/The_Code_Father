"""Poster images via Gemini. Owner: P4 (Team B).

Two jobs, both returning a JPEG path under MEDIA_DIR (Instagram needs JPEG, use 4:5, 1080x1350):
- edit_owner_photo(): turn one of the owner's photos into a poster with a short German headline.
- generate_mood_image(): an AI image for mood/atmosphere posts.
Real products are always shown with owner photos. Never generate a fake dish.
"""

from pathlib import Path


class ImageGenNotReady(RuntimeError):
    pass


async def edit_owner_photo(photo_path: Path, headline: str) -> Path:
    raise ImageGenNotReady("Gemini photo edit is not built yet (P4, Phase 1).")


async def generate_mood_image(prompt: str) -> Path:
    raise ImageGenNotReady("Gemini image generation is not built yet (P4, Phase 1).")
