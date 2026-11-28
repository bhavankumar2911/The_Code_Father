"""Shared plumbing for the LangChain sources (news, trends). Owner: P3 (Team A).

Pipeline (a LangChain runnable chain):  load articles  ->  Claude picks the relevant ones  ->  ContextItems

Rules that keep the output honest (CLAUDE.md §0):
- Claude only *selects* articles by index and writes German summary/hint text from the article text.
  Title, url and date always come from the feed, never from the model, so nothing is invented.
- Any failure (feed down, no API key, timeout, nothing relevant) returns the fixture marked "degraded".
- Results are cached per (cafe_id, source, date); "nothing relevant today" is cached as the degraded fixture. A live run that outlives the time budget keeps
  going in the background and fills the cache, so the next request is fast.
"""

import asyncio
import html
import logging
import os
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from time import struct_time

import feedparser
import httpx
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field

from app import db
from app.config import get_config
from app.context_sources.base import fixture_result
from app.llm.claude_client import complete_json
from app.schemas import ContextComponentResult, ContextItem

log = logging.getLogger("context")

# The aggregator allows 8s per source (routers/context.py). Stay under it.
BUDGET_S = 7.0
FEED_TIMEOUT_S = 5.0
MAX_ARTICLES = 25
MAX_ITEMS = 5

_background: set[asyncio.Task] = set()


@dataclass
class Article:
    title: str
    text: str
    url: str | None
    published: date | None


class NothingRelevant(LookupError):
    """The live data had no item a café can use. A normal outcome (common for trends), not an error."""


class Pick(BaseModel):
    index: int = Field(description="Index of the article in the list")
    summary: str = Field(description="1-2 German sentences, using only facts from that article")
    relevance_hint: str = Field(description="One German sentence: why this matters for a café post")
    tags: list[str] = []


class Picks(BaseModel):
    picks: list[Pick] = Field(description="At most 5. Empty if nothing is relevant.")


def _clean(raw: str, limit: int = 300) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def _date(parsed: struct_time | None) -> date | None:
    return date(parsed.tm_year, parsed.tm_mon, parsed.tm_mday) if parsed else None


async def fetch_feed(url: str, kind: str) -> list[Article]:
    """Download and parse one RSS feed. `kind` is "news" or "trends" (Google Trends has extra fields)."""
    async with httpx.AsyncClient(timeout=FEED_TIMEOUT_S, follow_redirects=True) as http:
        response = await http.get(url)
        response.raise_for_status()
    feed = feedparser.parse(response.content)  # bytes: feedparser reads the feed's own encoding
    articles: list[Article] = []
    for e in feed.entries[:MAX_ARTICLES]:
        if kind == "trends":
            text = _clean(e.get("ht_news_item_snippet") or e.get("ht_news_item_title") or "")
            url_ = e.get("ht_news_item_url") or e.get("link")
        else:
            text = _clean(e.get("summary", ""))
            url_ = e.get("link")
        if e.get("title"):
            articles.append(Article(_clean(e["title"], 200), text, url_, _date(e.get("published_parsed"))))
    return articles


TAVILY_QUERIES = [
    "Café Trends Getränke Gebäck Winter Advent Deutschland",
    "Instagram Trends Café Gastronomie Social Media Content Ideen",
]
Loader = Callable[[], Awaitable[list[Article]]]


def feed_loader(url: str, kind: str) -> Loader:
    async def load() -> list[Article]:
        return await fetch_feed(url, kind)

    return load


async def tavily_search(query: str) -> list[Article]:
    """One Tavily web search through LangChain. Recent results only (last week)."""
    from langchain_tavily import TavilySearch

    tool = TavilySearch(
        max_results=6, topic="news", time_range="week", search_depth="basic",
        tavily_api_key=get_config().tavily_api_key,
    )
    response = await asyncio.wait_for(tool.ainvoke({"query": query}), FEED_TIMEOUT_S)
    articles: list[Article] = []
    for r in response.get("results", []):
        if not r.get("title") or not r.get("content"):
            continue
        published = None
        if r.get("published_date"):
            try:
                published = parsedate_to_datetime(r["published_date"]).date()
            except (TypeError, ValueError):
                published = None
        articles.append(Article(_clean(r["title"], 200), _clean(r["content"], 400), r.get("url"), published))
    return articles


def tavily_loaders() -> list[Loader]:
    return [(lambda q=q: tavily_search(q)) for q in TAVILY_QUERIES]


def _select_prompts(kind: str, day: date) -> tuple[str, str]:
    what = {
        "news": "lokale Nachrichten aus Nürnberg und Franken",
        "trends": "Suchergebnisse aus dem Web zu Trends rund um Café, Getränke, Gebäck und Social Media",
    }[kind]
    system = (
        "Du hilfst einem kleinen Café in Nürnberg, Ideen für Instagram- und Facebook-Posts zu finden. "
        f"Du bekommst {what}. Wähle höchstens {MAX_ITEMS} Einträge aus, die das Café für einen Post nutzen kann: "
        "Veranstaltungen, Wetter, Feiertage und Saisonales, Verkehr oder Laufkundschaft in der Stadt, Essen und Trinken, "
        "Stimmung im Viertel. Lass alles weg, was nicht passt (Sport, Verbrechen, Politik, Unglücke, Prominente, "
        "fremdsprachige Einträge). Wenn nichts passt, gib eine leere Liste zurück.\n"
        "Bevorzuge Einträge der letzten 7 Tage. Ältere nimm nur, wenn sie noch aktuell sind (z. B. eine laufende Veranstaltung).\n"
        + (
            "Bei Trends nimm nur echte Trends oder konkrete Ideen (neues Getränk, Gebäck, Social-Media-Format). "
            "Keine Reiseführer, Rezeptsammlungen oder Werbeseiten.\n"
            if kind == "trends"
            else ""
        )
        + "Regeln: Schreibe auf Deutsch. Nutze für summary nur Fakten aus dem jeweiligen Eintrag, erfinde nichts "
        "(keine Zahlen, Orte, Termine oder Zitate, die nicht dort stehen)."
    )
    return system, f"Heute ist der {day.isoformat()}."


def _format_articles(articles: list[Article]) -> str:
    return "\n".join(
        f"[{i}] ({a.published.isoformat() if a.published else 'ohne Datum'}) {a.title} | {a.text}"
        for i, a in enumerate(articles)
    )


async def _pick(state: dict) -> dict:
    articles: list[Article] = state["articles"]
    if not articles:
        raise LookupError("The feeds returned no articles.")
    system, intro = _select_prompts(state["kind"], state["day"])
    picks = await complete_json(system, f"{intro}\n\n{_format_articles(articles)}", Picks, effort="low")
    return {**state, "picks": picks.picks}


def _to_result(state: dict) -> ContextComponentResult:
    articles: list[Article] = state["articles"]
    items: list[ContextItem] = []
    seen: set[int] = set()
    for p in state["picks"]:
        if not 0 <= p.index < len(articles) or p.index in seen:
            continue  # a made-up or repeated index is ignored, not trusted
        seen.add(p.index)
        a = articles[p.index]
        items.append(
            ContextItem(
                title=a.title,
                summary=p.summary,
                relevance_hint=p.relevance_hint,
                tags=p.tags,
                url=a.url,
                date=a.published,
            )
        )
        if len(items) == MAX_ITEMS:
            break
    if not items:
        raise NothingRelevant("Nothing relevant for a café post in the live data.")
    return ContextComponentResult(
        source=state["name"], status="ok", items=items, fetched_at=datetime.now(timezone.utc)
    )


def build_chain(name: str, kind: str, loaders: list[Loader]):
    """LangChain runnable: {day} -> articles -> Claude picks -> ContextComponentResult."""

    async def load(state: dict) -> dict:
        batches = await asyncio.gather(*(load_one() for load_one in loaders), return_exceptions=True)
        articles: list[Article] = []
        seen_urls: set[str] = set()
        for batch in batches:
            if isinstance(batch, Exception):
                log.warning("%s: a loader failed: %s", name, batch)
                continue
            for a in batch:
                if a.url and a.url in seen_urls:
                    continue
                if a.url:
                    seen_urls.add(a.url)
                articles.append(a)
        return {**state, "articles": articles[:MAX_ARTICLES]}

    return RunnableLambda(load) | RunnableLambda(_pick) | RunnableLambda(_to_result)


# ---------- daily cache ----------

def cache_get(name: str, cafe_id: int, day: date) -> ContextComponentResult | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT data FROM context_cache WHERE cafe_id = ? AND source = ? AND date = ?",
            (cafe_id, name, day.isoformat()),
        ).fetchone()
    return ContextComponentResult.model_validate_json(row["data"]) if row else None


def cache_put(result: ContextComponentResult, cafe_id: int, day: date) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO context_cache (cafe_id, source, date, data) VALUES (?, ?, ?, ?)",
            (cafe_id, result.source, day.isoformat(), result.model_dump_json()),
        )


# ---------- entry point used by NewsSource / TrendsSource ----------

async def _live(name: str, kind: str, loaders: list[Loader], cafe_id: int, day: date) -> ContextComponentResult:
    try:
        result = await build_chain(name, kind, loaders).ainvoke({"name": name, "kind": kind, "day": day})
    except NothingRelevant as e:
        # Remember it for the day so we don't pay for the same empty answer on every request.
        # The cached fixture keeps status="degraded", so it is never shown as live data.
        log.info("%s: %s Serving the fixture for today.", name, e)
        result = fixture_result(name)
    cache_put(result, cafe_id, day)
    return result


def _log_background_failure(task: asyncio.Task) -> None:
    _background.discard(task)
    if not task.cancelled() and task.exception():
        log.warning("background context run failed: %s", task.exception())


def _has_claude_credentials() -> bool:
    return bool(get_config().anthropic_api_key or os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


async def fetch_with_fallback(
    name: str, kind: str, loaders: list[Loader], cafe_id: int, day: date
) -> ContextComponentResult:
    cached = cache_get(name, cafe_id, day)
    if cached:
        return cached
    if not _has_claude_credentials():
        log.info("%s: no Anthropic credentials set, serving fixture", name)
        return fixture_result(name)
    task = asyncio.ensure_future(_live(name, kind, loaders, cafe_id, day))
    _background.add(task)
    task.add_done_callback(_log_background_failure)
    try:
        # shield: on timeout the run keeps going and fills the cache for the next request
        return await asyncio.wait_for(asyncio.shield(task), BUDGET_S)
    except asyncio.TimeoutError:
        log.warning("%s: live run over %.0fs budget, serving fixture (cache fills in background)", name, BUDGET_S)
    except Exception as error:
        log.warning("%s: live run failed (%s), serving fixture", name, error)
    return fixture_result(name)
