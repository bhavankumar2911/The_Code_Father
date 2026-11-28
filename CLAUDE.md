# CLAUDE.md — TheCodeFathers: "The Social Media Person for Small Cafés"

> **Time box: 2 hours, 6 people (P1–P6).** Build in contract-first order, use mocks and fixtures freely,
> and don't stop for perfection. When this file conflicts with a chat message, this file wins
> until P1 (integration lead) updates it.

---

## 0. Anti-slop rules: always follow `slop-checker/`

`slop-checker/` is our anti-slop kit. **Read `slop-checker/CLAUDE.md` before your first change and follow it
in this project too.** Its sample app (a painting-quote helper in `slop-checker/site/`) is only there as an
example, so don't edit anything inside `slop-checker/`. What carries over:

1. **The bar is "the checks pass", not "looks finished".** Nothing is done until `node checks/all.mjs` prints
   `RESULT: all checks passed`. Run it before you say you are finished. A hook in `.claude/settings.json` runs it
   after every edit and before Claude stops, the same way the kit does. Also run the tests for the area you
   touched (`pytest` for backend, `npx tsc --noEmit && npm run lint` for frontend).
2. **`checks/all.mjs` reuses the kit's slop markers** (`slop-checker/checks/slop-scan.mjs`) over `frontend/src`,
   `backend/app`, `backend/data/synthetic` and `backend/data/fixtures`. It refuses filler text, unfinished markers
   (`TODO`, `TBD`, `FIXME`, `XXX`), template leftovers, chatbot leftovers, "coming soon" promises,
   placeholder domains, committed secrets and invalid JSON.
3. **Never weaken a check, the hook or the self-test to get to green.** Fix the cause instead. A check that can't fail proves nothing.
4. **Don't invent facts.** No made-up prices, opening hours, menu items, events, discounts, distances or
   "confirmed by" entries. If a rule or fact isn't known, ask the person who owns it.
   - Synthetic data is allowed **only** in `backend/data/synthetic/` and `backend/data/fixtures/`, and it must say
     it's synthetic or a fixture where a person could mistake it for real.
   - **Generated captions follow the same rule:** a caption may only state facts that appear in the `DailyContext`
     (see `GROUNDING_RULES` in `backend/app/llm/prompts.py`).
5. **No promises of features that aren't built.** If something isn't ready, the UI and API say so honestly. For
   example, `POST /posts` with `schedule_at` returns 501 until scheduling exists, so nothing is ever shown as
   "scheduled" that won't be published. Fixture data from a context source is always `status="degraded"`.
6. **Before opening a PR, follow `slop-checker/.claude/skills/pre-pr-review/SKILL.md`:** run the checks, have one
   fresh reviewer read the diff against this file, and write `REVIEW.md` with a verdict.
7. **When real café data arrives** (after the visit), each confirmed business rule (opening hours, prices, the
   owner's tone) becomes a case with the answer the owner confirmed and who confirmed it, as in
   `slop-checker/cases/cases.json`. Only the owner can change a confirmed answer.

---

## 1. Product in one paragraph

Small cafés need visibility, but their Instagram/Facebook posts are often **five months apart**.
Posting takes 30 seconds, so that isn't the problem. These are:
**remembering** (it's never urgent), **deciding what to post**, **writing the caption** (blank box at 10pm),
and **keeping it up**. We don't build a posting tool. We build *the person* who reminds the owner,
has the ideas, and does the writing:

1. **Nudges**: a Telegram message at the configured time (default 09:00): *"Neuer Kuchen heute? Schick mir ein Foto."*
   The owner replies with a photo. That's their whole job.
2. **Plans ahead**: it knows the calendar (Christkindlesmarkt, rainy weekends, holidays), local news, global trends,
   the menu and sales, and suggests posts before the owner thinks of them.
3. **Writes and posts**: German captions in the owner's voice, hashtags, posting time, Instagram + Facebook together.
   The owner taps ✅.
4. **Gives options**: every day it creates **N suggestions (configurable, default 3)**. The owner can pick **one or more**,
   and can revise any of them with a free-text instruction.
5. **Handles the rest (v1 scope)**: drafts **replies to IG/FB comments** for the owner to approve.
   *(Google reviews and the weekly performance note are out of scope for v1.)*

**Pitch:** *"He doesn't need a posting tool. He has Instagram. He needs someone who reminds him, has the ideas,
and does the writing. We built that person."*

**Validation (cafe visit):** ask the owner *why they stopped posting*. If the answer is "I don't care about Instagram",
drop this idea and ask what they *do* care about.

---

## 2. Architecture (from the whiteboard sketch)

```
                ┌──────────────────────── CONTEXT ────────────────────────┐
                │  Calendar     News*      Sales      Menu      Trends*   │
                │ (holidays,  (local RSS) (synthetic (synthetic (global/  │
                │  events,                  CSV)      JSON)     food)     │
                │  weather)       * = via LangChain ("LC" in the sketch)  │
                └───────────────────────────┬─────────────────────────────┘
                                            │  GET /context  (aggregates all components)
                                            ▼
          Owner photo library ──►  LLM (Claude: ideas, captions, hashtags, timing)
          (Telegram / upload)      + OpenAI image edit (menu/owner photo → poster)
                                            │
                                            ▼
                                 CONTENT: N suggestions  (GET/POST /suggestions)
                                            │   owner selects 1..N, revises via free text
                                            ▼
                               SOCIAL MEDIA: Meta Graph API → Instagram + Facebook
```

### Tech stack (decided, don't change without P1)

| Layer | Choice |
|---|---|
| Backend | Python 3.11+, **FastAPI**, Pydantic v2, `httpx`, APScheduler |
| DB / storage | **SQLite** (`backend/data/app.db`) + local files (`backend/data/media/`) |
| Text LLM | **Claude** via the `anthropic` SDK. Default model `claude-opus-5-5` (set with `CLAUDE_MODEL`). Structured output with `messages.parse` + Pydantic and server-side refusal fallbacks, all in `llm/claude_client.py` |
| Image model | **Google Gemini image** via `google-genai` (set with `GEMINI_IMAGE_MODEL`; check the current model name) |
| News + Trends | **LangChain** (RSS/web-search tools + Claude for filtering and summarising) |
| Nudge channel | **Telegram** bot (`python-telegram-bot`, long polling, no webhook needed) |
| Posting | **Meta Graph API** (Instagram content publishing + Facebook Page photos) |
| Frontend | **Next.js (React) web app**, Tailwind. UI designs come later, so keep styling swappable |
| Data | **Synthetic only** for now (fictional Nürnberg café). Real café data comes later |

Single café for now: `cafe_id = 1` everywhere, but keep `cafe_id` in schemas/tables for later.

---

## 3. Repository layout and ownership

**Each person owns their files. Don't edit files owned by someone else without telling them.**
`schemas.py` is the shared contract and only P1 changes it (ask in chat and P1 merges it).

```
CLAUDE.md                    P1  this file
checks/all.mjs, hook.mjs     P1  anti-slop checks (reuse slop-checker markers). Never weaken them
.github/workflows/           P1  CI: pipeline.yml ("Checks") and basic-ci.yml ("Basic CI"), see §8
tools/basic-ci.mjs           P1  copy of the kit's basic CI checks, run by basic-ci.yml
.claude/settings.json        P1  runs checks/hook.mjs after every edit and before Claude stops
slop-checker/                --  anti-slop kit, read-only reference (rules + pre-PR review skill)
.env.example                 P1  copy to .env (never commit .env)
backend/
  app/
    main.py                  P1  FastAPI app, router mounting, CORS, lifespan (starts DB + scheduler)
    config.py                P1  env loading (pydantic-settings), today() in Europe/Berlin
    schemas.py               P1  ★ SHARED CONTRACT: all request/response models
    db.py                    P1  SQLite tables + helpers
    scheduler.py             P1  APScheduler: daily nudge + scheduled posts (`schedule_post()`, both built)
    routers/
      settings.py            P1  GET/PUT /settings (PUT reschedules the nudge)
      media.py               P1  POST/GET /media, GET /media/files/{name}
      context.py             P1  GET /context (aggregator) + one GET /context/<name> per REGISTRY source
      suggestions.py         P4  /suggestions endpoints (stores every version, returns the latest)
      posts.py               P6  /posts endpoints
      comments.py            P6  /comments endpoints
    context_sources/
      __init__.py            P1  REGISTRY: add one line per new source
      base.py                P1  ContextSource protocol, fixture_result(), ok_result()
      calendar.py            P2  holidays (BY), local events, weather
      sales.py               P2  synthetic sales → best sellers, slow movers
      menu.py                P2  synthetic menu → seasonal/new items
      news.py                P3  LangChain: local news
      trends.py              P3  LangChain: global/food/social trends
    llm/
      claude_client.py       P4  complete_json(): structured output + retry + refusal fallback
      prompts.py             P4  prompt templates (German output) + GROUNDING_RULES
      image_gen.py           P4  OpenAI: edit a menu/owner photo → poster (plain crop as fallback)
      generator.py           P4  generate(), revise(), draft_comment_reply()
    integrations/
      meta.py                P6  publish IG + FB (DRY_RUN built), comments
      telegram_bot.py        P2  bot process: /start + photo intake built; ✅ buttons in Phase 2
      telegram_notify.py     P2  send_message(), send_nudge(): plain Bot API calls used by the scheduler
  data/
    synthetic/               P2  cafe_profile.json (+ menu.json, sales.csv, events.json, photos/*.jpg)
    fixtures/                each source owner: <source>.json, plus suggestions.json, comments.json,
                                 daily_context.json (input for P4 in Phase 1)
    media/                   (gitignored) uploaded + generated images
    app.db                   (gitignored)
  tests/test_smoke.py        P1  every endpoint returns schema-valid data (Gate G0)
  tests/test_core.py         P1  context cache + scheduled-posts job
  tests/conftest.py          P1  every test runs with blank keys and no internet (test_offline.py guards it)
  requirements.txt           P1  (others append their deps in their PRs)
  scripts/smoke.sh           P1  curl every endpoint of a running API
  scripts/reset_demo.sh      A   wipe DB + media for a clean demo
frontend/                    P5  Next.js 16 app (read frontend/AGENTS.md: this Next.js differs from older versions)
  src/app/                       page.tsx (Heute), einstellungen/, beitraege/
  src/components/                SuggestionsBoard, SuggestionCard, SettingsForm, PostsAndComments, Nav
  src/lib/types.ts               mirrors schemas.py. Update in the same PR as a schema change
  src/lib/api.ts                 the only file that calls the backend; NEXT_PUBLIC_USE_MOCKS switch
  src/mocks/                     copies of backend/data/fixtures
```

---

## 4. API contract

Base URL: `http://localhost:8000`. All dates are `YYYY-MM-DD` (Europe/Berlin). All responses are JSON per `schemas.py`.

| Method | Path | Owner | Purpose |
|---|---|---|---|
| GET | `/health` | P1 | liveness |
| GET / PUT | `/settings` | P1 | suggestion count, posting days, nudge config, platforms, voice |
| POST | `/media` | P1 | upload owner photo(s) (multipart). Also used by the Telegram bot |
| GET | `/media` | P1 | list the owner's photo library (newest first) |
| GET | `/media/files/{name}` | P1 | static file serving. **Must be publicly reachable for Instagram** (tunnel) |
| GET | `/context/calendar?date=` | P2 | holidays, local events (e.g. Christkindlesmarkt), weather forecast |
| GET | `/context/sales?date=` | P2 | best sellers, slow movers, weekday patterns |
| GET | `/context/menu?date=` | P2 | menu items, new/seasonal items, today's specials |
| GET | `/context/news?date=` | P3 | relevant local news (LangChain) |
| GET | `/context/trends?date=` | P3 | relevant global food/social trends (LangChain) |
| GET | `/context?date=` | P1 | **calls every registered component concurrently** and returns `DailyContext` |
| POST | `/suggestions` | P4 | generate a batch `{date?, count?, photo_ids?}`. `count` defaults to `settings.suggestion_count` |
| GET | `/suggestions?date=` | P4 | **"give the posts"**: latest batch for the date (generates one if none exists) |
| POST | `/suggestions/{id}/revise` | P4 | `{instruction: str, regenerate_image: bool}` returns a new version of that suggestion |
| POST | `/posts` | P6 | `{suggestion_ids: [..], platforms: ["instagram","facebook"], schedule_at?: datetime}`. **Multiple allowed** |
| GET | `/posts` | P6 | post history and status |
| GET | `/comments` | P6 | recent IG/FB comments, each with an LLM-drafted German reply |
| POST | `/comments/{id}/reply` | P6 | `{text}`: send the (possibly edited) reply |

### Context component rules (P1 defines and P2/P3 implement)

Every component implements the same interface and registers itself:

```python
class ContextSource(Protocol):
    name: str                                   # "calendar" | "news" | "sales" | "menu" | "trends"
    async def fetch(self, cafe_id: int, date: date) -> ContextComponentResult: ...
```

- `/context/<name>` is a thin wrapper around `fetch()`. `/context` runs **all REGISTRY sources with `asyncio.gather`**,
  using a **per-source timeout of 8s**.
- **A source must never break `/context`.** On error or timeout it returns its `data/fixtures/<name>.json` with
  `status="degraded"`.
- Caching is done once, in the aggregator (`routers/context.py`): a result with `status="ok"` is stored per
  `(cafe_id, source, date)` in SQLite and reused, so the demo doesn't re-hit external APIs. Degraded results are
  never cached. Sources don't need their own cache. `scripts/reset_demo.sh` clears it with the DB.
- Adding a new context component should only require a new file in `context_sources/` plus a registry entry.

### Core schemas (P1 writes these in Phase 0. Field names are binding)

```python
class ContextItem(BaseModel):
    title: str
    summary: str                # 1–2 sentences, can be German or English
    relevance_hint: str         # why this matters for a café post today
    tags: list[str] = []
    url: str | None = None
    date: date | None = None

class ContextComponentResult(BaseModel):
    source: str
    status: Literal["ok", "degraded", "error"]
    items: list[ContextItem]
    fetched_at: datetime

class CafeProfile(BaseModel):
    cafe_id: int; name: str; city: str; description: str
    voice_samples: list[str]    # past captions → style matching
    base_hashtags: list[str]

class DailyContext(BaseModel):
    cafe: CafeProfile
    date: date
    components: dict[str, ContextComponentResult]

class Suggestion(BaseModel):
    id: str; batch_id: str; date: date
    idea: str                   # short headline: "Lebkuchen-Latte zum Christkindlesmarkt"
    caption_de: str
    hashtags: list[str]
    image_url: str              # /media/files/...
    image_source: Literal["owner_photo", "owner_photo_ai_edited", "ai_generated"]
    source_photo_id: str | None
    recommended_time: time
    rationale: str              # which context items inspired it (shown in UI)
    context_refs: list[str]     # e.g. ["calendar:Christkindlesmarkt", "weather:Regen"]
    version: int = 1
    parent_id: str | None = None

class SuggestionBatch(BaseModel):
    batch_id: str; date: date; suggestions: list[Suggestion]

class NudgeConfig(BaseModel):
    enabled: bool = True
    time: time = time(9, 0)
    days: list[Literal["mon","tue","wed","thu","fri","sat","sun"]]
    message: str = "Neuer Kuchen heute? Schick mir ein Foto. 📸"
    telegram_chat_id: int | None = None      # captured by the bot on /start

class Settings(BaseModel):
    suggestion_count: int = Field(3, ge=1, le=5)
    posting_days: list[Literal["mon","tue","wed","thu","fri","sat","sun"]]
    posting_time: time | None = None         # None → use each suggestion's recommended_time
    platforms: list[Literal["instagram","facebook"]] = ["instagram","facebook"]
    nudge: NudgeConfig
    language: Literal["de"] = "de"

class Post(BaseModel):
    id: str; suggestion_id: str
    platform: Literal["instagram","facebook"]
    status: Literal["scheduled","publishing","published","failed","dry_run"]
    scheduled_at: datetime | None; published_at: datetime | None
    meta_post_id: str | None; permalink: str | None; error: str | None
```

---

## 5. Work split — three teams, six people

The teams follow the pipeline in the sketch: **Context → LLM → Content / Social Media**.

| Team | Members | Owns | Team contact |
|---|---|---|---|
| **Team A: Context** | P2, P3 | Everything that goes *into* the LLM: the 5 context sources, synthetic data, LangChain, plus the Telegram bot (photo intake) | P3 |
| **Team B: Core & Brain** | P1, P4 | Backend skeleton, contracts, DB, `/context` aggregator, scheduler, LLM + image generation, `/suggestions` | P1 (also overall integration lead) |
| **Team C: Delivery** | P5, P6 | Everything the owner sees or that leaves the system: web app, Meta posting, comment replies | P6 |

- Each team works on its own branches (`a/...`, `b/...`, `c/...`) and its **team contact** coordinates inside the team.
- **Cross-team questions go to the team contact**, and contract changes go to P1.
- Handoffs between teams happen only through the endpoints and schemas in §4.

### P1 (Team B) — Backend core, contracts and integration lead
- Phase 0: repo init, `schemas.py`, FastAPI skeleton with **stub routes that return fixtures for every endpoint**,
  `.env.example`, `requirements.txt`. This unblocks everyone.
- `db.py` (tables: settings, media, suggestion_batches, suggestions, posts, comments, context_cache).
- `/settings`, `/media` (upload + static serving), `context_sources/base.py` + registry, `/context` aggregator.
- `scheduler.py`: daily nudge job (reads `settings.nudge`, calls P2's `telegram_notify.send_nudge`), and runs
  scheduled posts (calls P6's publisher at `schedule_at`). Reschedules when settings change.
- **Scheduled posts are built on the scheduler side.** To switch scheduling on, P6 replaces the 501 in
  `routers/posts.py`: build each `Post` with `status="scheduled"` and `scheduled_at`, then call
  `scheduler.schedule_post(post)`. It stores the post, publishes it at that time via `meta.publish()` and writes
  the result back. It raises `ValueError` for a time in the past. Scheduled posts survive a restart; one whose
  time passed while the API was down is marked `failed` with a reason and is not posted late.
  `db.save_post / get_post / list_posts / get_suggestion` are shared helpers for the posts table.
- Owns `main`: reviews and merges PRs, runs `scripts/smoke.sh` after every merge, keeps this file current.

### P2 (Team A) — Context: Calendar, Sales, Menu + synthetic data + Telegram bot
- `data/synthetic/`: fictional café profile (e.g. "Café Morgenrot", Nürnberg-Gostenhof) with 5–8 German `voice_samples`,
  `menu.json` (with seasonal flags), `sales.csv` (~60 days), `events.json` (Christkindlesmarkt: opens Fri 27 Nov 2026,
  runs to 24 Dec; Advent Sundays; local markets), and 6–10 sample photos in `photos/`.
- `calendar.py`: `holidays` lib (`subdiv="BY"`), events.json, weather from **Open-Meteo** (free, no key) → "rainy weekend" items.
- `sales.py` + `menu.py`: derive items like "Bestseller diese Woche", "Langsam verkaufend → bewerben", "Neu auf der Karte".
- Fixtures for all three sources.
- Phase 2 — Telegram: `telegram_bot.py` (separate process: `/start` stores `chat_id` via `PUT /settings`;
  incoming photo → `POST /media` → `POST /suggestions` → sends the top preview + a link to the web app with ✅ inline buttons),
  and `telegram_notify.py` (`send_nudge()`, `send_preview()` using plain Bot API `httpx` calls).

### P3 (Team A) — Context: News + Trends (LangChain, the "LC" in the sketch)
- `news.py`: LangChain RSS/feed loader for local Nürnberg/Franken news (and optionally a web-search tool such as Tavily if
  a key exists). Claude filters to the **3–5 items relevant for a café post** and fills `relevance_hint`.
- `trends.py`: global food/drink/social trends (web search via LangChain + Claude summarisation). Reliability matters more
  than freshness here, so fall back to a curated fixture.
- Strict 8s budget per source, with daily cache. Fixtures for both.
- Phase 2: help P4 with prompt quality (German tone, hashtag relevance), then do end-to-end testing.

### P4 (Team B) — LLM and content generation (`/suggestions`)
- `claude_client.py`: Claude call that returns **structured JSON validated by Pydantic**. Retry once on validation failure.
- `prompts.py`: system prompt = café profile + voice samples. Rules: German, short, warm, no clichés, ≤ 10 hashtags
  (mix of local + topical + `base_hashtags`), **N distinct angles** (no two suggestions on the same idea), each with a
  `rationale` and `context_refs`.
- `image_gen.py` (OpenAI): **edit a real photo into a poster** (better light and framing, 4:5 1080×1350, short headline
  printed on it). Output JPEG (Instagram requires JPEG). If the edit fails or no OpenAI key is set, the plain 4:5 crop of
  the same photo is used.
  *Rule: every post image starts from a real photo, the seeded menu photos (`menu-<item>`, run
  `backend/scripts/seed_photos.py`) or a photo the owner sent. No fully AI-generated pictures, and the edit prompt
  forbids adding, removing or changing the food. If no photo is found, the suggestion stays text-only.*
- `generator.py`: `generate(date, count, photo_ids) -> SuggestionBatch` (today's owner photo if the post is about it,
  otherwise the closest menu photo), `revise(suggestion_id, instruction, regenerate_image) -> Suggestion` (new version, `parent_id` set).
- Phase 1: build against `data/fixtures/daily_context.json`, **not** live `/context`. Phase 2: switch to live.
- Expose `draft_comment_reply(comment_text, post_caption) -> str` for P6.

### P5 (Team C) — Frontend (Next.js)
- Phase 0–1: build against **mock JSON that matches `schemas.py`** (`frontend/src/mocks/`), with an env flag to switch to the real API.
- **Today / Suggestions screen**
  - N suggestion cards in a **horizontally scrollable** carousel. Each card is scrollable on its own: image, caption, hashtags,
    time, and a collapsible "Warum heute?" (rationale).
  - **Multi-select** checkbox per card.
  - **One free-text input per card** ("Was soll ich ändern?") + "Überarbeiten" button → `POST /suggestions/{id}/revise`.
    The card swaps to the new version (keep a "Vorherige Version" toggle).
  - Sticky footer: platform toggles (IG/FB), "Jetzt posten", and a count of selected → `POST /posts`.
    Add a "Planen" button only once scheduling works end to end (anti-slop rule 5).
- **Settings screen**: suggestion count (1–5), posting days (weekday chips), posting time, nudge config
  (on/off, time, days, message text, Telegram connection status), platforms.
- **Posts and comments screen**: post status list. Comment list with an editable drafted reply and a "Senden" button.
- UI text in **German**. Keep components presentational so the coming UI designs can restyle them.

### P6 (Team C) — Meta integration (posting + comments)
- **Phase 0, start immediately**: Meta developer app, IG Business/Creator account linked to a FB Page, long-lived **Page
  access token**, collect `META_PAGE_ID` and `META_IG_USER_ID`. Permissions needed: `instagram_basic`,
  `instagram_content_publish`, `instagram_manage_comments`, `pages_show_list`, `pages_read_engagement`,
  `pages_manage_posts`, `pages_manage_engagement`. If blocked at T+60, stay on `META_DRY_RUN=true` for the demo.
- Set up the public tunnel (`cloudflared tunnel --url http://localhost:8000`) and set `PUBLIC_BASE_URL`.
  Instagram fetches the image **by public URL**, so localhost won't work.
- `meta.py`:
  - Instagram: `POST /{ig-user-id}/media` (`image_url`, `caption`) → `POST /{ig-user-id}/media_publish` (`creation_id`).
  - Facebook: `POST /{page-id}/photos` (`url`, `caption`).
  - Caption = `caption_de` + blank line + hashtags. Each selected suggestion becomes its **own post** on each platform.
  - Scheduling is done by **our scheduler** (P1), not Meta.
  - `DRY_RUN`: log the exact payload, store `status="dry_run"`, return a fake id.
  - Comments: fetch recent comments on our posts (IG `/{media-id}/comments`, FB `/{post-id}/comments`), draft a reply with
    P4's `draft_comment_reply`, and send it on approval (IG `/{comment-id}/replies`, FB `/{comment-id}/comments`).
- `routers/posts.py`, `routers/comments.py`.
- Watch the IG content-publishing rate limit (posts per 24h). Use DRY_RUN while testing and post for real only in the demo.

---

## 6. Implementation order (dependency-driven, per team)

**Rule: nobody waits.** If a dependency isn't ready, code against the schema plus a fixture or mock.
All three teams work **in parallel in every phase**. The only blocking step is Team B publishing the contracts (Gate G0).

### Dependency graph between teams

```
            ┌──────────── Team B: Core & Brain (P1, P4) ────────────┐
 T+0  ────► │ G0: schemas.py + stub API  ──► DB/settings/media      │
            │        │                       /context aggregator ◄──┼──── Team A sources (registry)
            │        │                       generator (fixture) ───┼──► live /suggestions ──┐
            └────────┼───────────────────────────────────────────────┘                        │
                     │                                                                         │
            ┌────────▼──── Team A: Context (P2, P3) ────┐                                      │
            │ synthetic data ─► calendar/sales/menu     │                                      │
            │ LangChain spike ─► news/trends            │──► feeds /context                    │
            │ Telegram bot token ─► bot (needs /media,  │──► photo intake ─────────────────────┤
            │                       /suggestions)       │                                      │
            └───────────────────────────────────────────┘                                      ▼
            ┌──────────── Team C: Delivery (P5, P6) ────────────────────────────────────── E2E demo
            │ Meta app/token setup (T+0) ─► publisher DRY_RUN ─► real IG+FB ─► comments    ▲
            │ Next.js on mocks ─► wire to real /suggestions, /posts, /settings ────────────┘
            └──────────────────────────────────────────────────────────────────────────────
```

**Cross-team handoffs (the only points where one team waits for another):**

| # | From → To | What | Needed by |
|---|---|---|---|
| H1 | B → A, C | `schemas.py` + stub API (Gate G0) | T+15 |
| H2 | A → B | all 5 sources registered in `context_sources/` | T+55 |
| H3 | B → C | real `POST/GET /suggestions` + `/revise` | T+60 |
| H4 | B → A | real `/media` + `/suggestions` for the Telegram bot | T+60 |
| H5 | C → B | `meta.publish()` callable for the scheduled-posts job | T+70 |
| H6 | A → B | `telegram_notify.send_nudge()` for the nudge job | T+75 |
| H7 | B → C | `draft_comment_reply()` for comment replies | T+75 |

---

### Phase 0 — Setup and contracts (T+0 → T+15)

> **Boilerplate already done (Gate G0 is met locally):** `schemas.py`, every §4 endpoint answering with fixture
> data, SQLite, settings/media, the `/context` aggregator, the scheduler nudge job, the Meta DRY_RUN publisher, the
> Telegram `/start` and photo intake, 12 passing backend tests, and the Next.js app with all three screens running on
> mocks. Each stub says in its docstring what replaces it and in which phase.
> **What's left in Phase 0:** everyone clones `github.com/bhavankumar2911/The_Code_Father` and gets the app
> running (§8). `slop-checker/` is committed as a normal folder. Phase 0 spikes and setup below still apply.

| Team | Member | Task | Blocked by |
|---|---|---|---|
| **B** | **P1** | repo is pushed. Protect `main`, check that everyone can run §8, start merging Team PRs | — |
| B | P4 | scratch-script spike: Claude structured JSON output + Gemini photo edit. Draft prompts | — |
| A | P2 | create the Telegram bot (BotFather). Write `data/synthetic/` (café profile, menu, sales, events, photos) | — |
| A | P3 | pick RSS feeds and a search tool, spike LangChain + Claude summarisation | — |
| C | P5 | run the frontend on mocks, get to know `src/lib/api.ts` and the components | — |
| C | P6 | **Meta app, IG/FB linking, long-lived token** (the slowest external step), start the tunnel | — |

**✅ Gate G0 (T+15), owned by Team B:** `uvicorn app.main:app` runs and every endpoint in §4 returns schema-valid stub data.

---

### Phase 1 — Build in parallel against contracts (T+15 → T+60)

**Team A: Context**
| Member | Task | Depends on |
|---|---|---|
| P2 | `calendar.py` (holidays BY, events, Open-Meteo weather), `sales.py`, `menu.py` + fixtures | G0 (`base.py`) |
| P3 | `news.py`, `trends.py` via LangChain + Claude filtering, 8s budget, daily cache, fixtures | G0 (`base.py`) |

**Team B: Core & Brain**
| Member | Task | Depends on |
|---|---|---|
| P1 | `db.py`, `/settings`, `/media` (upload + static), registry + `/context` aggregator, scheduler skeleton | G0 |
| P4 | `generator.py` + `image_gen.py` on `fixtures/daily_context.json`, `POST/GET /suggestions`, `/revise` | G0 |

**Team C: Delivery**
| Member | Task | Depends on |
|---|---|---|
| P5 | Suggestions screen on mocks: carousel, multi-select, per-card revise input, sticky post footer | G0 (schema only) |
| P6 | `meta.py` publisher in DRY_RUN, `POST/GET /posts`, finish real-token setup | G0 |

**✅ Gate G1 (T+60):**
- **A:** `GET /context/<each>` returns data (degraded allowed). All 5 sources are registered (H2).
- **B:** `GET /context` aggregates all 5. `POST /suggestions` returns N real suggestions with images (H3).
- **C:** the frontend renders mock suggestions end to end. `POST /posts` works in DRY_RUN.

---

### Phase 2 — Wire teams together (T+60 → T+95)

**Team A: Context**
| Member | Task | Depends on |
|---|---|---|
| P2 | Telegram bot: `/start` → store chat_id, photo → `/media` → `/suggestions` → preview + ✅. `telegram_notify.py` | H4 (B) |
| P3 | tune prompts/tone/hashtags together with P4 using real context. Write the demo script | G1 |

**Team B: Core & Brain**
| Member | Task | Depends on |
|---|---|---|
| P4 | switch the generator to live `/context`. `draft_comment_reply()` for Team C (H7) | H2 (A) |
| P1 | nudge job + scheduled-posts job, merge PRs, run `smoke.sh` after every merge | H5 (C), H6 (A) |

**Team C: Delivery**
| Member | Task | Depends on |
|---|---|---|
| P5 | switch to the real API (suggestions, revise, `POST /posts`). Settings screen. Posts and comments screen | H3 (B) |
| P6 | real IG+FB publishing (if token ready, else stay on DRY_RUN). `/comments` + reply | H7 (B), tunnel |

**✅ Gate G2 (T+95), all teams:** nudge arrives on Telegram → owner sends a photo → N suggestions in the web app →
select 2, revise 1 → post to IG+FB (real or dry-run) → comment reply drafted and sent.

---

### Phase 3 — Freeze and demo (T+95 → T+120)

| Team | Task |
|---|---|
| **A** | reset and seed the demo (`scripts/reset_demo.sh`), make sure every source has a working fixture, own the demo script and narration |
| **B** | **T+100 feature freeze.** P1 merges bug fixes only and keeps `main` green |
| **C** | final UI polish, confirm the real Meta post (or a clean DRY_RUN display), drive the demo click-through |

- Rehearse the full loop twice on a clean DB.
- Demo hook: today is **28 Nov 2026**, the Christkindlesmarkt is running and it's Advent weekend, so the context visibly drives the ideas.


---

## 7. Configuration

`.env` (never commit it. Copy from `.env.example`):
```
ANTHROPIC_API_KEY=
CLAUDE_MODEL=claude-opus-5-5
GEMINI_API_KEY=
GEMINI_IMAGE_MODEL=            # current Gemini image model id
TAVILY_API_KEY=                # optional, for LangChain web search
TELEGRAM_BOT_TOKEN=
META_GRAPH_VERSION=            # current Graph API version, e.g. v2x.0
META_PAGE_ID=
META_IG_USER_ID=
META_PAGE_ACCESS_TOKEN=
META_DRY_RUN=true
PUBLIC_BASE_URL=               # tunnel URL serving /media/files
DATABASE_PATH=backend/data/app.db
MEDIA_DIR=backend/data/media
TZ=Europe/Berlin
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_USE_MOCKS=true
```

User-facing settings (suggestion count, posting days, nudge time/days/message, platforms) live in the **`settings` table**
behind `GET/PUT /settings`, not in env vars.

---

## 8. Commands

```bash
# setup (once)
cp .env.example .env                                # fill in keys; META_DRY_RUN=true is fine to start
grep NEXT_PUBLIC .env.example > frontend/.env.local # NEXT_PUBLIC_USE_MOCKS=false to use the real API

# anti-slop checks: must print "RESULT: all checks passed" before you say you're done
node checks/all.mjs

# backend
cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000          # API docs: http://localhost:8000/docs
pytest -q                                           # backend tests

# telegram bot (separate terminal)
cd backend && python -m app.integrations.telegram_bot

# frontend
cd frontend && npm install && npm run dev           # http://localhost:3000
npx next typegen && npx tsc --noEmit && npm run lint   # frontend checks (typegen first: a fresh clone has no route types yet)

# public tunnel for Instagram image URLs
cloudflared tunnel --url http://localhost:8000

# smoke test every endpoint of a running API / reset demo state
./backend/scripts/smoke.sh
./backend/scripts/reset_demo.sh
```

**Windows:** use `python` instead of `python3`, activate the venv with `.venv\Scripts\activate`
(PowerShell: `.venv\Scripts\Activate.ps1`), and run the `.sh` scripts from Git Bash.

### CI (GitHub Actions)

Two workflows run on every pull request and on every push to `main`:

| Check | Workflow | What it runs |
|---|---|---|
| **Checks** | `pipeline.yml` | `node checks/all.mjs`, then `pytest -q` in `backend/`, then `next typegen`, `tsc --noEmit` and `npm run lint` in `frontend/` |
| **Basic CI** | `basic-ci.yml` | `node tools/basic-ci.mjs`: valid JSON, no secrets, no `.env*` file committed (only `.env.example` is allowed), no file over 1 MB. On a PR it also needs `REVIEW.md` with `Verdict: PASS` for exactly the code in the PR |

- **`REVIEW.md` must be the last commit of a PR** (§0 rule 6). Any commit after the review fails Basic CI.
- **CI has no `.env` and no keys.** `backend/tests/conftest.py` blanks every key and refuses real network
  access in all tests, so a test can't spend money or depend on the internet. A test that needs "live"
  behaviour fakes the call (monkeypatch or `httpx.MockTransport`).
- **A key-shaped string in any tracked file fails Basic CI**, also in tests. Build fake keys from parts.
- Run both locally before pushing: `node checks/all.mjs` and `node tools/basic-ci.mjs`.
- The checks only block a merge once `main` has a branch rule that requires `Checks` and `Basic CI`.

---

## 9. Team rules (for humans and Claude Code)

1. **Stay in your lane.** Only edit files you own (§3). Need a change elsewhere? Ask the owner in chat.
2. **`schemas.py` is the contract.** Only P1 edits it. Breaking changes get announced in chat before merging.
3. **Fixtures first.** Every external call (news, trends, weather, Claude, Gemini, Meta, Telegram) has a fallback, so the demo
   never dies on the network. Mark fallbacks `status="degraded"`; never fail silently.
4. **Git:** branch per team/task (`a/news`, `b/generator`, `c/suggestions-ui`), small PRs, P1 merges to `main`. Pull `main` at least every
   30 minutes. Never commit `.env`, `app.db`, or `data/media/`.
5. **Language:** code, comments and commits in English. All owner-facing text (captions, UI, Telegram) in **German**.
6. **No secrets in logs or the frontend.** Meta/Claude/Gemini keys stay in the backend.
7. **Keep it simple.** No auth, no multi-tenant, no Docker, no extra services within the 2 hours. Put "later" ideas
   in `BACKLOG.md` at the root, not as `TODO` comments in code (the slop scan refuses them).
8. **Out of scope for v1:** Google reviews replies, the weekly performance note ("this post brought the most visits"),
   WhatsApp, real POS integration, final UI design.
9. **Done means green.** `node checks/all.mjs` passes, the tests for your area pass, and you have said what you
   didn't do. See §0.
