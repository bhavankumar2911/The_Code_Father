"""Post images. Owner: P4 (Team B).

Every function returns the filename of a 4:5, 1080x1350 JPEG under MEDIA_DIR (Instagram
needs JPEG), registered in the media table with source="generated".
- crop_owner_photo(): local crop of an owner photo, no AI. Always available.
- edit_owner_photo(): OpenAI turns an owner photo into a poster with a short German headline.
- generate_mood_image(): OpenAI image for mood/atmosphere posts.
Real products are always shown with owner photos. Never generate a fake dish.
OpenAI needs OPENAI_API_KEY and OPENAI_IMAGE_MODEL; without them ImageGenNotReady is raised.
"""

import base64
import io
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageOps

from app import db
from app.config import get_config

POST_SIZE = (1080, 1350)
# Portrait size every GPT image model accepts; cropped to 4:5 afterwards.
OPENAI_SIZE = "1024x1536"
OPENAI_TIMEOUT_S = 90.0

_KEEP_CENTRED = "Keep all text well inside the frame, away from the top and bottom edges."
_EDIT_PROMPT = (
    "Turn this photo from our café into an Instagram poster. Keep the food or drink exactly as it is: "
    "do not add, remove or change any product. You may improve light and framing. "
    "Add this English headline in clean, legible type: \"{headline}\". "
    f"No other text, no prices, no logos. {_KEEP_CENTRED}"
)
_PRODUCT_PROMPT = (
    "Realistic food photograph for a small café menu: {prompt}. "
    "Show exactly this item and nothing else on the plate or in the cup, matching the description. "
    "Natural light, wooden table, shallow depth of field. "
    "No text, no logos, no prices, no people, no hands."
)
_MOOD_PROMPT = (
    "Atmospheric photo for a small café in Nürnberg: {prompt}. "
    "No food, no drinks, no text, no logos, no recognisable people."
)


class ImageGenNotReady(RuntimeError):
    pass


class ImageGenError(RuntimeError):
    pass


def _save_post_image(img: Image.Image) -> str:
    img = ImageOps.fit(img.convert("RGB"), POST_SIZE, Image.Resampling.LANCZOS)
    media_dir = get_config().media_path
    media_dir.mkdir(parents=True, exist_ok=True)
    media_id = uuid.uuid4().hex
    name = f"{media_id}.jpg"
    img.save(media_dir / name, "JPEG", quality=90)
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO media (id, cafe_id, filename, source, uploaded_at) VALUES (?, ?, ?, ?, ?)",
            (media_id, db.CAFE_ID, name, "generated", datetime.now(timezone.utc).isoformat()),
        )
    return name


def _open(photo_path: Path) -> Image.Image:
    return ImageOps.exif_transpose(Image.open(photo_path))


def crop_owner_photo(photo_path: Path) -> str:
    return _save_post_image(_open(photo_path))


def _openai():
    cfg = get_config()
    if not cfg.openai_api_key or not cfg.openai_image_model:
        raise ImageGenNotReady("OPENAI_API_KEY or OPENAI_IMAGE_MODEL is not set.")
    from openai import AsyncOpenAI

    return AsyncOpenAI(api_key=cfg.openai_api_key, timeout=OPENAI_TIMEOUT_S, max_retries=1), cfg.openai_image_model


def _decode(response) -> Image.Image:
    b64 = response.data[0].b64_json if response.data else None
    if not b64:
        raise ImageGenError("OpenAI returned no image.")
    return Image.open(io.BytesIO(base64.b64decode(b64)))


async def edit_owner_photo(photo_path: Path, headline: str) -> str:
    client, model = _openai()
    buf = io.BytesIO()
    _open(photo_path).convert("RGB").save(buf, "JPEG", quality=90)
    try:
        response = await client.images.edit(
            model=model,
            image=("photo.jpg", buf.getvalue(), "image/jpeg"),
            prompt=_EDIT_PROMPT.format(headline=headline),
            size=OPENAI_SIZE,
            quality=get_config().openai_image_quality,
            output_format="jpeg",
        )
    except Exception as e:
        raise ImageGenError(f"OpenAI image edit failed: {e}") from e
    return _save_post_image(_decode(response))


async def generate_mood_image(prompt: str) -> str:
    client, model = _openai()
    try:
        response = await client.images.generate(
            model=model,
            prompt=_MOOD_PROMPT.format(prompt=prompt),
            size=OPENAI_SIZE,
            quality=get_config().openai_image_quality,
            output_format="jpeg",
        )
    except Exception as e:
        raise ImageGenError(f"OpenAI image generation failed: {e}") from e
    return _save_post_image(_decode(response))


async def generate_product_image(prompt: str) -> str:
    """An AI image of a menu item that has no owner photo. The prompt must come from the menu description."""
    client, model = _openai()
    try:
        response = await client.images.generate(
            model=model,
            prompt=_PRODUCT_PROMPT.format(prompt=prompt),
            size=OPENAI_SIZE,
            quality=get_config().openai_image_quality,
            output_format="jpeg",
        )
    except Exception as e:
        raise ImageGenError(f"OpenAI image generation failed: {e}") from e
    return _save_post_image(_decode(response))
