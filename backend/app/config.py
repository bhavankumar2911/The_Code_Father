"""Environment configuration. Owner: P1.

Reads the repo-root `.env`. Relative paths are resolved against `backend/`.
"""

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
FIXTURES_DIR = DATA_DIR / "fixtures"
SYNTHETIC_DIR = DATA_DIR / "synthetic"


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_DIR / ".env", extra="ignore")

    anthropic_api_key: str = ""
    claude_model: str = "claude-opus-5-5"

    openai_api_key: str = ""
    openai_image_model: str = "gpt-image-2"
    # "low" is several times faster than "medium" and cheaper; "high" is slowest. Set OPENAI_IMAGE_QUALITY in .env.
    openai_image_quality: str = "low"

    tavily_api_key: str = ""

    telegram_bot_token: str = ""

    meta_graph_version: str = ""
    meta_page_id: str = ""
    meta_ig_user_id: str = ""
    meta_page_access_token: str = ""
    meta_dry_run: bool = True

    public_base_url: str = ""

    database_path: str = "data/app.db"
    media_dir: str = "data/media"
    tz: str = "Europe/Berlin"

    frontend_origin: str = "http://localhost:3000"

    @property
    def database_file(self) -> Path:
        return _resolve(self.database_path)

    @property
    def media_path(self) -> Path:
        return _resolve(self.media_dir)


def _resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else BACKEND_DIR / p


@lru_cache
def get_config() -> Config:
    return Config()


def today() -> date:
    """Today's date in the café's timezone."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo(get_config().tz)).date()
