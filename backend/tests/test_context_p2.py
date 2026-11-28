"""Calendar, sales, menu sources and Telegram helpers. Owner: P2 (Team A). No network."""

import asyncio
from pathlib import Path
from datetime import date, time

import pytest

from app.context_sources import calendar, menu, sales
from app.schemas import Post, Suggestion

DEMO = date(2026, 11, 28)  # Saturday, Christkindlesmarkt running, 1st Advent tomorrow


@pytest.fixture()
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from app import db
    from app.config import get_config

    get_config.cache_clear()
    db.init_db()
    yield
    get_config.cache_clear()


def titles(items):
    return [i.title for i in items]


def test_menu_demo_day():
    t = titles(menu.menu_items(DEMO))
    assert "Neu auf der Karte: Lebkuchen-Latte" in t
    assert "Tagesspezial: Zimtschnecke" in t  # Saturday special
    assert not any("Zwetschgendatschi" in x for x in t)  # out of season in November


def test_menu_summaries_say_synthetic():
    assert all(i.summary.startswith("Synthetische Karte: ") for i in menu.menu_items(DEMO))


def test_sales_demo_day():
    items = sales.sales_items(DEMO)
    t = titles(items)
    assert "Bestseller diese Woche: Apfelstrudel" in t
    assert "Langsam verkaufend: Hafer-Chai" in t
    assert any(x.startswith("Samstag:") for x in t)
    assert all(i.summary.startswith("Synthetische Verkaufsdaten: ") for i in items)


def test_sales_outside_data_raises_so_aggregator_degrades():
    with pytest.raises(sales.NoSalesData):
        sales.sales_items(date(2027, 3, 1))


def _forecast(code_sat: int, rain_sat: float):
    return {
        DEMO: {"code": 3, "tmax": 5.0, "tmin": 1.0, "rain_mm": 0.0},
        date(2026, 11, 29): {"code": 3, "tmax": 6.0, "tmin": 2.0, "rain_mm": 0.0},
        date(2026, 12, 5): {"code": code_sat, "tmax": 4.0, "tmin": 0.0, "rain_mm": rain_sat},
    }


def test_weather_rain_weekend_item():
    t = titles(calendar.weather_items(date(2026, 11, 30), _forecast(61, 4.0)))
    assert "Regen am Wochenende" in t


def test_weather_dry_weekend_has_no_rain_item():
    t = titles(calendar.weather_items(DEMO, _forecast(1, 0.0)))
    assert "Wetter heute: bewölkt" in t
    assert "Regen am Wochenende" not in t


def test_calendar_ok_and_cached(tmp_db, monkeypatch):
    calls = []

    async def fake_forecast(day):
        calls.append(day)
        return _forecast(61, 3.0)

    monkeypatch.setattr(calendar, "fetch_forecast", fake_forecast)
    r = asyncio.run(calendar.CalendarSource().fetch(1, DEMO))
    assert r.status == "ok"
    assert "Christkindlesmarkt läuft" in titles(r.items)
    assert "1. Advent" in titles(r.items)
    asyncio.run(calendar.CalendarSource().fetch(1, DEMO))
    assert len(calls) == 1  # second call served from context_cache


def test_calendar_weather_down_is_degraded_not_cached(tmp_db, monkeypatch):
    async def broken(day):
        raise OSError("network down")

    monkeypatch.setattr(calendar, "fetch_forecast", broken)
    r = asyncio.run(calendar.CalendarSource().fetch(1, DEMO))
    assert r.status == "degraded"
    assert "Christkindlesmarkt läuft" in titles(r.items)
    assert calendar._cached(1, DEMO) is None


def test_bavarian_holiday_included():
    t = titles(calendar.holiday_items(date(2026, 12, 22)))
    assert any("Weihnacht" in x for x in t)


def test_preview_text_fits_telegram_limit():
    from app.integrations.telegram_notify import PHOTO_CAPTION_LIMIT, preview_keyboard, preview_text

    s = Suggestion(
        id="abc-1", batch_id="b", date=DEMO, idea="Idee", caption_de="x" * 2000, hashtags=["#nürnberg"],
        image_url="/media/files/a.jpg", image_source="owner_photo", source_photo_id=None,
        recommended_time=time(9, 0), rationale="r", context_refs=[],
    )
    text = preview_text(s, 3, "http://localhost:3000")
    assert len(text) <= PHOTO_CAPTION_LIMIT
    assert "Vorschlag 1 von 3" in text
    assert preview_keyboard(s)["inline_keyboard"][0][0]["callback_data"] == "post:abc-1"


def test_outcome_text_never_claims_dry_run_was_published():
    from app.integrations.telegram_bot import outcome_text

    p = Post(id="1", suggestion_id="s", platform="instagram", status="dry_run", scheduled_at=None,
             published_at=None, meta_post_id=None, permalink=None, error=None)
    text = outcome_text([p])
    assert "NICHT öffentlich" in text and "veröffentlicht" not in text


def test_seed_photos_maps_menu_items_and_skips_watermarked(tmp_path, monkeypatch):
    import importlib.util

    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "seed.db"))
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    from app import db
    from app.config import get_config

    get_config.cache_clear()
    spec = importlib.util.spec_from_file_location(
        "seed_photos", Path(__file__).resolve().parents[1] / "scripts" / "seed_photos.py"
    )
    seed_photos = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed_photos)

    first = seed_photos.seed()
    assert seed_photos.seed() == first  # idempotent
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT mp.menu_item_id, m.filename FROM menu_photos mp JOIN media m ON m.id = mp.media_id"
        ).fetchall()
    mapped = {r["menu_item_id"]: r["filename"] for r in rows}
    assert len(mapped) == first[0]
    assert "mandelkuchen" not in mapped  # watermarked photo is never in the library
    assert set(mapped) <= {i["id"] for i in menu.load_menu()["items"]}
    assert all((tmp_path / "media" / f).is_file() and f.endswith(".jpg") for f in mapped.values())
    get_config.cache_clear()


def test_publishable_follows_photos_json(tmp_path, monkeypatch):
    import json

    from app.config import SYNTHETIC_DIR

    test_seed_photos_maps_menu_items_and_skips_watermarked(tmp_path, monkeypatch)
    from app import db

    doc = json.loads((SYNTHETIC_DIR / "photos.json").read_text(encoding="utf-8"))
    expected = {p["menu_item_id"]: int(p["publishable"]) for p in doc["photos"] if p["usable"]}
    with db.connect() as conn:
        rows = conn.execute("SELECT menu_item_id, publishable FROM menu_photos").fetchall()
    assert {r["menu_item_id"]: r["publishable"] for r in rows} == expected


def test_telegram_errors_never_contain_the_token(monkeypatch):
    import httpx

    from app.config import get_config
    from app.integrations import telegram_notify

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:SECRETTOKENVALUE")
    get_config.cache_clear()

    def handler(request):
        return httpx.Response(403, json={"ok": False, "description": "Forbidden: bot was blocked by the user"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        telegram_notify.httpx, "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )
    with pytest.raises(telegram_notify.TelegramSendError) as exc:
        asyncio.run(telegram_notify.send_message(1, "Hallo"))
    assert "SECRETTOKENVALUE" not in str(exc.value)
    assert exc.value.__cause__ is None and exc.value.__suppress_context__
    get_config.cache_clear()


def test_weekend_on_sunday_is_only_that_sunday():
    sun = date(2026, 11, 29)
    forecast = {
        sun: {"code": 61, "tmax": 5.0, "tmin": 1.0, "rain_mm": 3.0},
        date(2026, 12, 5): {"code": 61, "tmax": 4.0, "tmin": 0.0, "rain_mm": 3.0},
    }
    rain = [i for i in calendar.weather_items(sun, forecast) if i.title == "Regen am Wochenende"]
    assert rain and "Samstag" not in rain[0].summary
