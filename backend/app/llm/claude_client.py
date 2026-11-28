"""Thin Claude wrapper: structured output validated by Pydantic. Owner: P4 (Team B).

Used by the generator (P4), news/trends filtering (P3) and comment replies (P6).
Server-side refusal fallbacks are on: if the model declines, the API re-runs the
request on a fallback model inside the same call.
"""

from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

from app.config import get_config

T = TypeVar("T", bound=BaseModel)

_client: anthropic.AsyncAnthropic | None = None


class ClaudeError(RuntimeError):
    pass


def client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        key = get_config().anthropic_api_key
        _client = anthropic.AsyncAnthropic(api_key=key) if key else anthropic.AsyncAnthropic()
    return _client


async def complete_json(system: str, user: str, output: type[T], effort: str = "medium") -> T:
    """Ask Claude for a response matching `output`. Retries once on invalid output."""
    last_error: Exception | None = None
    for _ in range(2):
        try:
            response = await client().beta.messages.parse(
                model=get_config().claude_model,
                max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={"effort": effort},
                system=system,
                messages=[{"role": "user", "content": user}],
                output_format=output,
            )
        except ValidationError as e:
            last_error = e
            continue
        if response.stop_reason == "refusal":
            raise ClaudeError("Claude declined the request (refusal).")
        if response.stop_reason == "max_tokens":
            last_error = ClaudeError("Response hit max_tokens before finishing.")
            continue
        if response.parsed_output is not None:
            return response.parsed_output
        last_error = ClaudeError("Response had no parsed output.")
    raise ClaudeError(f"No valid structured output after retry: {last_error}")
