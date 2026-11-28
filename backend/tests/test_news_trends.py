"""News + trends sources (P3). Claude and the network are replaced by fakes; no real API calls."""

import asyncio
from datetime import date

import pytest

from app.context_sources import langchain_common as lc
from app.context_sources.news import NewsSource
from app.context_sources.trends import TrendsSource

DAY = date(2026, 11, 28)
ARTICLES = [
    lc.Article("Neue Brücke eröffnet", "Die Brücke verbindet zwei Orte.", "https://example.test/a", date(2026, 11, 27)),
    lc.Article("Spiel gestern", "Ein Fußballspiel.", "https://example.test/b", date(2026, 11, 27)),
]


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    monkeypatch.setenv("TAVILY_API_KEY", "")  # tests never use the real key from .env
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "t.db"))
    from app import db
    from app.config import get_config

    get_config.cache_clear()
    db.init_db()
    yield
    get_config.cache_clear()


def fake_feed(monkeypatch, articles=ARTICLES):
    async def fetch(url, kind):
        return list(articles)

    monkeypatch.setattr(lc, "fetch_feed", fetch)


def fake_claude(monkeypatch, picks, delay=0.0):
    calls = []

    async def complete(system, user, output, effort="medium"):
        calls.append(user)
        await asyncio.sleep(delay)
        return lc.Picks(picks=picks)

    monkeypatch.setattr(lc, "complete_json", complete)
    return calls


def pick(index, summary="Zusammenfassung."):
    return lc.Pick(index=index, summary=summary, relevance_hint="Passt zum Café.", tags=["lokal"])


def test_live_result_takes_title_url_date_from_feed_not_from_model(monkeypatch):
    fake_feed(monkeypatch)
    fake_claude(monkeypatch, [pick(0)])
    r = asyncio.run(NewsSource().fetch(1, DAY))
    assert r.status == "ok" and r.source == "news"
    item = r.items[0]
    assert (item.title, item.url, item.date) == ("Neue Brücke eröffnet", "https://example.test/a", date(2026, 11, 27))
    assert item.summary == "Zusammenfassung."


def test_made_up_or_repeated_indices_are_ignored(monkeypatch):
    fake_feed(monkeypatch)
    fake_claude(monkeypatch, [pick(7), pick(-1), pick(1), pick(1)])
    r = asyncio.run(NewsSource().fetch(1, DAY))
    assert [i.title for i in r.items] == ["Spiel gestern"]


def test_nothing_relevant_serves_degraded_fixture(monkeypatch):
    fake_feed(monkeypatch)
    fake_claude(monkeypatch, [])
    r = asyncio.run(TrendsSource().fetch(1, DAY))
    assert r.status == "degraded" and r.source == "trends" and r.items


def test_feed_failure_serves_degraded_fixture(monkeypatch):
    async def boom(url, kind):
        raise RuntimeError("network down")

    monkeypatch.setattr(lc, "fetch_feed", boom)
    fake_claude(monkeypatch, [pick(0)])
    r = asyncio.run(NewsSource().fetch(1, DAY))
    assert r.status == "degraded" and r.items


def test_claude_failure_serves_degraded_fixture(monkeypatch):
    fake_feed(monkeypatch)

    async def boom(*a, **k):
        raise RuntimeError("no api key")

    monkeypatch.setattr(lc, "complete_json", boom)
    assert asyncio.run(NewsSource().fetch(1, DAY)).status == "degraded"


def test_second_call_same_day_comes_from_cache(monkeypatch):
    fake_feed(monkeypatch)
    calls = fake_claude(monkeypatch, [pick(0)])

    async def twice():
        return await NewsSource().fetch(1, DAY), await NewsSource().fetch(1, DAY)

    first, second = asyncio.run(twice())
    assert first.status == second.status == "ok"
    assert len(calls) == 1


def test_nothing_relevant_is_cached_for_the_day_as_degraded(monkeypatch):
    fake_feed(monkeypatch)
    calls = fake_claude(monkeypatch, [])

    async def twice():
        return await TrendsSource().fetch(1, DAY), await TrendsSource().fetch(1, DAY)

    first, second = asyncio.run(twice())
    assert first.status == second.status == "degraded"
    assert len(calls) == 1  # the empty answer is not paid for twice


def test_transient_failure_is_not_cached(monkeypatch):
    async def boom(url, kind):
        raise RuntimeError("network down")

    monkeypatch.setattr(lc, "fetch_feed", boom)
    fake_claude(monkeypatch, [pick(0)])
    asyncio.run(NewsSource().fetch(1, DAY))
    assert lc.cache_get("news", 1, DAY) is None


def test_over_budget_serves_fixture_then_background_run_fills_cache(monkeypatch):
    monkeypatch.setattr(lc, "BUDGET_S", 0.05)
    fake_feed(monkeypatch)
    fake_claude(monkeypatch, [pick(0)], delay=0.2)

    async def run():
        first = await NewsSource().fetch(1, DAY)
        await asyncio.sleep(0.4)  # let the shielded background run finish
        return first, await NewsSource().fetch(1, DAY)

    first, second = asyncio.run(run())
    assert first.status == "degraded"
    assert second.status == "ok"


def test_prompt_lists_articles_with_indices(monkeypatch):
    fake_feed(monkeypatch)
    calls = fake_claude(monkeypatch, [pick(0)])
    asyncio.run(NewsSource().fetch(1, DAY))
    assert "[0] (2026-11-27) Neue Brücke eröffnet" in calls[0] and "[1] (2026-11-27) Spiel gestern" in calls[0]


def test_without_claude_credentials_serves_fixture_without_network(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)

    async def must_not_run(url, kind):
        raise AssertionError("the feed must not be fetched without credentials")

    monkeypatch.setattr(lc, "fetch_feed", must_not_run)
    assert asyncio.run(NewsSource().fetch(1, DAY)).status == "degraded"


def test_trends_uses_tavily_when_key_is_set_and_dedupes_urls(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-tavily-key")
    from app.config import get_config

    get_config.cache_clear()
    queries = []

    async def search(query):
        queries.append(query)
        return [lc.Article("Cinnamon Roll Latte", "Zimt im Latte.", "https://example.test/latte", date(2026, 11, 27))]

    monkeypatch.setattr(lc, "tavily_search", search)

    async def no_feed(url, kind):
        raise AssertionError("Google Trends must not be used when Tavily is available")

    monkeypatch.setattr(lc, "fetch_feed", no_feed)
    calls = fake_claude(monkeypatch, [pick(0)])
    r = asyncio.run(TrendsSource().fetch(1, DAY))
    assert r.status == "ok" and r.items[0].title == "Cinnamon Roll Latte"
    assert len(queries) == len(lc.TAVILY_QUERIES)
    assert calls[0].count("Cinnamon Roll Latte") == 1  # same url from both queries appears once


def test_trends_without_tavily_key_uses_google_trends_feed(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "")
    from app.config import get_config

    get_config.cache_clear()
    seen = []

    async def fetch(url, kind):
        seen.append(url)
        return list(ARTICLES)

    monkeypatch.setattr(lc, "fetch_feed", fetch)
    fake_claude(monkeypatch, [pick(0)])
    assert asyncio.run(TrendsSource().fetch(1, DAY)).status == "ok"
    assert seen == ["https://trends.google.com/trending/rss?geo=DE"]
