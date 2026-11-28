# TheCodeFathers: social media assistant for a small café

A café owner sends one photo. The app reads what is going on today (weather, holidays, events, the menu, sales,
local news, trends), writes a few ready-to-post Instagram and Facebook ideas, turns the owner's real photo into a
poster, lets the owner change anything, asks for a confirmation, and posts. It also drafts replies to comments.

The demo café is a fictional one, "Café Morgenrot" in Nürnberg-Gostenhof. All café data (menu, sales, events,
photos) is synthetic and labelled as such. Project rules and the team split are in [`CLAUDE.md`](CLAUDE.md).

---

## 1. The whole flow at a glance

```mermaid
flowchart TD
    A([Reminder in Telegram<br/>at the time set in Settings]) --> B[Owner sends a photo<br/>to the Telegram bot]
    B --> C[Bot uploads it: POST /media<br/>then POST /suggestions]
    C --> D[Backend builds today's context<br/>5 sources, cached, with fallbacks]
    D --> E[Claude writes N ideas, captions,<br/>hashtags, best time, reason]
    E --> F[Each idea gets a real photo<br/>edited into a poster by OpenAI]
    F --> G[Owner reviews in the web app<br/>or in the Telegram preview]
    G --> H{Happy with it?}
    H -- Modify image or text --> I[POST /suggestions/id/revise<br/>new version, old ones kept]
    I --> G
    H -- Continue --> J[Select ideas and platforms,<br/>press Post]
    J --> K{{Confirmation:<br/>Post to Instagram and Facebook?}}
    K -- No, go back --> G
    K -- Yes --> L[POST /posts]
    L --> M{META_DRY_RUN?}
    M -- true --> N[Logged only, status dry_run,<br/>nothing is published]
    M -- false --> O[Meta Graph API publishes<br/>to Instagram and Facebook]
    O --> P[Comments are fetched,<br/>Claude drafts a reply]
    P --> Q[Owner edits the draft<br/>and presses Send]
```

## 2. Architecture

```mermaid
flowchart LR
    subgraph Owner
      TG[Telegram app]
      WEB[Phone browser]
    end
    subgraph Frontend["Frontend (Next.js, port 3000)"]
      UI[Today, Posts, Settings screens]
      API[src/lib/api.ts<br/>the only code that calls the backend]
      MOCK[src/mocks/<br/>demo data]
    end
    subgraph Backend["Backend (FastAPI, port 8000)"]
      R[Routers: settings, media, context,<br/>suggestions, posts, comments]
      GEN[generator.py + prompts.py]
      IMG[image_gen.py]
      CTX[context_sources/<br/>calendar, sales, menu, news, trends]
      SCH[scheduler.py<br/>daily reminder job]
      MET[meta.py]
      NOT[telegram_notify.py]
      DB[(SQLite<br/>data/app.db)]
      FILES[(data/media/<br/>image files)]
    end
    BOT[Telegram bot process<br/>telegram_bot.py]
    EXT1[Claude API]
    EXT2[OpenAI image API]
    EXT3[Open-Meteo, RSS, Tavily]
    EXT4[Meta Graph API]
    EXT5[Telegram Bot API]

    WEB --> UI --> API
    API -- real mode --> R
    API -. demo mode .-> MOCK
    TG <--> EXT5
    EXT5 <--> BOT
    BOT -- HTTP --> R
    R --> GEN --> EXT1
    GEN --> IMG --> EXT2
    GEN --> CTX --> EXT3
    R --> MET --> EXT4
    SCH --> NOT --> EXT5
    R --> DB
    IMG --> FILES
    R --> FILES
```

The frontend and the bot only talk to the backend over HTTP. Secrets (Claude, OpenAI, Meta, Telegram keys) live in
the backend `.env`. The frontend never sees them.

## 3. How suggestions are made

```mermaid
flowchart TD
    S([POST /suggestions<br/>or GET /suggestions when none exist today]) --> C1
    subgraph Context["Context (runs in parallel, with a time limit per source)"]
      C1[calendar<br/>Bavarian holidays, events, Open-Meteo weather]
      C2[sales<br/>best seller, slow mover, riser, how busy]
      C3[menu<br/>new items, specials, seasonal items]
      C4[news<br/>RSS feed, Claude keeps the relevant 3 to 5]
      C5[trends<br/>Tavily searches, Claude keeps what a café can use]
    end
    C1 --> M
    C2 --> M
    C3 --> M
    C4 --> M
    C5 --> M
    M{Source answered<br/>in time?}
    M -- yes, ok --> CA[Cached for the day]
    M -- no or failed --> FB[Fixture served,<br/>marked degraded, not cached]
    CA --> P
    FB --> P
    P[Prompt = rules + café profile + context<br/>+ owner photos as images + menu photo list]
    P --> CL{Claude reachable?}
    CL -- no --> FX[Labelled fixture suggestions]
    CL -- yes --> D[N drafts: idea, caption, hashtags,<br/>time, reason, context refs, chosen photo]
    D --> V[Clean up: max 10 hashtags,<br/>drop context refs that are not in the context]
    V --> PH{Chosen photo exists?}
    PH -- no --> TX[Text-only suggestion, no picture]
    PH -- yes --> ED[OpenAI edits the photo into a poster,<br/>the prompt forbids changing the food]
    ED -- fails --> CR[Plain 4:5 crop of the same photo]
    ED --> SV[(Saved to data/media and the media table)]
    CR --> SV
    SV --> OUT([Stored as a batch, returned to the app])
    TX --> OUT
    FX --> OUT
```

Rules the generator follows (see `backend/app/llm/prompts.py`):
- A caption may only state facts that are in the context: products, prices, times, events, offers.
- Every picture starts from a real photo (a menu photo seeded as `menu-<item>`, or one the owner sent).
  If no matching photo exists, the suggestion stays text-only instead of showing a wrong product.
- Everything is written in English. Menu and place names keep their German spelling.

## 4. Changing a suggestion (the "Modify" flow)

```mermaid
flowchart TD
    A[Card asks:<br/>Are you happy with this image?] --> B{Owner choice}
    B -- Continue --> SEL[Card is marked as selected]
    B -- Modify --> T{What to change?}
    T -- The image --> IM{How?}
    T -- The text --> TXT[Type a request or tap a quick option]
    IM -- Pick one of my photos --> PH[revise with photo_id<br/>photo used as it is, caption adjusted]
    IM -- Describe a new image --> DS[revise with regenerate_image = true]
    TXT --> RV[revise with regenerate_image = false]
    PH --> NEW
    DS --> NEW
    RV --> NEW[New version v2, v3, ...<br/>Previous and Next buttons keep the old ones]
    NEW --> A
```

## 5. Posting and comments

```mermaid
flowchart TD
    P1[Owner presses Post] --> CF[Confirmation sheet<br/>lists every post and platform]
    CF -- Yes --> PR[POST /posts<br/>one post per idea and platform]
    PR --> SC{schedule_at set?}
    SC -- yes --> E501[501: scheduling is not wired to the API yet,<br/>the app only offers Post now]
    SC -- no --> DR{META_DRY_RUN}
    DR -- true --> D1[Payload logged, fake id,<br/>status dry_run]
    DR -- false --> RC{Meta config complete?<br/>token, page id, IG user id,<br/>PUBLIC_BASE_URL}
    RC -- no --> F1[status failed with the reason]
    RC -- yes --> IG[Instagram: create media from the public image URL,<br/>then publish]
    RC -- yes --> FBK[Facebook: post the photo to the Page]
    IG --> ST[status published + permalink]
    FBK --> ST
    D1 --> SAVE[(posts table)]
    ST --> SAVE
    F1 --> SAVE
    SAVE --> RES[App shows the result<br/>and the Posts tab lists it]

    SAVE --> CM[GET /comments]
    CM --> DRY2{META_DRY_RUN}
    DRY2 -- true --> FIX[Fixture comments]
    DRY2 -- false --> FETCH[Fetch comments of published posts]
    FETCH --> DRAFT[Claude drafts a short reply]
    FIX --> OWN
    DRAFT --> OWN[Owner edits the draft, presses Send]
    OWN --> RP[POST /comments/id/reply<br/>replied once, never twice]
```

Instagram only accepts an image it can download from a public URL, so real posting needs `PUBLIC_BASE_URL`
(a tunnel such as `cloudflared tunnel --url http://localhost:8000`).

## 6. Reminders and the Telegram bot

```mermaid
sequenceDiagram
    actor Owner
    participant Bot as Telegram bot (telegram_bot.py)
    participant API as Backend API
    participant Sch as Scheduler
    participant TGAPI as Telegram Bot API

    Owner->>Bot: /start
    Bot->>API: PUT /settings (nudge.telegram_chat_id)
    Note over Bot,API: Only the first chat is linked. Other chats are refused.
    Sch->>TGAPI: Reminder text + app link (cron: time and days from Settings)
    TGAPI->>Owner: The reminder message from Settings
    Owner->>Bot: Photo
    Bot->>API: POST /media, then POST /suggestions
    API-->>Bot: Batch of suggestions
    Bot->>Owner: Preview of the first idea with a ✅ button
    Owner->>Bot: Taps ✅
    Bot->>API: POST /posts (platforms from Settings)
    API-->>Bot: Posts and their status
    Bot->>Owner: Published, test mode (not public), or failed per platform
```

The bot's own replies are still written in German.

Why a chat id is needed: the bot token says who sends, the chat id says who receives. Telegram only lets a bot
write to someone who started it, and `/start` stores that chat id. **Only one program can poll a bot token at a
time.** If a second copy runs (for example on a teammate's PC), Telegram answers
`terminated by other getUpdates request` and `/start` reaches the wrong backend.

The Settings screen has a **Send a test reminder now** button (`POST /nudge/test`). It sends the saved reminder
immediately and returns a clear error if no chat is linked.

## 7. The web app (frontend)

| Screen | Path | What it does |
|---|---|---|
| Today | `/` | Swipeable idea cards, double-tap or **Continue** to select, **Modify** (image or text), version history, floating post bar, confirmation sheet, success screen |
| Posts | `/beitraege` | Status of every post (Posted, Test mode, Failed) and comments with an editable drafted reply |
| Settings | `/einstellungen` | Suggestions per day, posting days and time, platforms, reminder on or off, time, days, message, reminders per day and interval, test button, unsaved-changes bar |

- **Demo mode** (`NEXT_PUBLIC_USE_MOCKS=true`) runs without a backend on the data in `frontend/src/mocks/` and the
  sample photos in `frontend/public/mock/`. Image edits are only simulated there (a colour tweak).
- **Real mode** (`NEXT_PUBLIC_USE_MOCKS=false`) talks to `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`).
- `frontend/src/lib/types.ts` mirrors `backend/app/schemas.py`. Change both together.

## 8. Backend API

| Method | Path | Purpose |
|---|---|---|
| GET, PUT | `/settings` | Owner settings (count, days, time, platforms, reminder) |
| POST | `/nudge/test` | Send the saved Telegram reminder now |
| POST, GET | `/media`, `/media/files/{name}` | Upload photos, list the library, serve files |
| GET | `/context`, `/context/{source}` | Today's context, all sources or one |
| POST | `/suggestions` | Generate a batch |
| GET | `/suggestions`, `/suggestions/{id}` | Today's batch (latest versions), one suggestion |
| POST | `/suggestions/{id}/revise` | New version: `instruction`, `regenerate_image`, optional `photo_id` |
| POST, GET | `/posts` | Publish now (501 with `schedule_at`), list posts |
| GET | `/comments` | Comments with drafted replies |
| POST | `/comments/{id}/reply` | Send a reply |
| GET | `/health` | Liveness check |

Interactive docs: `http://localhost:8000/docs`.

## 9. Where data is kept

- **SQLite** `backend/data/app.db`: tables `settings`, `media`, `suggestion_batches`, `suggestions`, `posts`,
  `comments`, `context_cache`.
- **Image files** `backend/data/media/`: the database stores a row per image (id, filename, source, time) and the
  suggestion stores the path `/media/files/<name>`. Keep the database and the folder together.
- Neither is committed to git. A new machine starts empty: run `python scripts/seed_photos.py` to load the demo
  photos into the library.

## 10. Modes and fallbacks

| Situation | What happens |
|---|---|
| `META_DRY_RUN=true` (default) | Nothing is published. Posts get status `dry_run` and the UI says "test mode" |
| A context source fails or times out | Its fixture is used, marked `degraded`, and not cached |
| Claude is unreachable | Labelled fixture suggestions are returned |
| OpenAI poster edit fails | Plain 4:5 crop of the same photo |
| No matching photo | Text-only suggestion |
| `POST /posts` with `schedule_at` | `501`. The scheduler job code exists, but the API does not use it yet |

## 11. Run it locally

```bash
# once
cp .env.example .env                                  # fill in the keys; keep META_DRY_RUN=true to start
echo "NEXT_PUBLIC_USE_MOCKS=true" > frontend/.env.local   # false to use the real backend

# backend (Windows: python, .venv\Scripts\activate, run .sh scripts in Git Bash)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/seed_photos.py                         # load the demo photos into the library
uvicorn app.main:app --reload --port 8000

# telegram bot (separate terminal, only one copy per bot token in the world)
cd backend && python -m app.integrations.telegram_bot

# frontend
cd frontend
npm install
npx next typegen && npm run dev                       # http://localhost:3000
```

Checks before a pull request:

```bash
node checks/all.mjs                                   # must print "RESULT: all checks passed"
cd backend && pytest -q                               # backend tests
cd frontend && npx next typegen && npx tsc --noEmit && npm run lint
```

## 12. Environment variables (names only, never commit values)

| Variable | Used for |
|---|---|
| `ANTHROPIC_API_KEY`, `CLAUDE_MODEL` | Ideas, captions, revisions, comment replies, news and trend filtering |
| `OPENAI_API_KEY`, `OPENAI_IMAGE_MODEL`, `OPENAI_IMAGE_QUALITY` | Poster edits (`low` is fastest, `high` slowest) |
| `TAVILY_API_KEY` | Trend searches (optional) |
| `TELEGRAM_BOT_TOKEN` | Reminders and the bot |
| `META_GRAPH_VERSION`, `META_PAGE_ID`, `META_IG_USER_ID`, `META_PAGE_ACCESS_TOKEN`, `META_DRY_RUN` | Instagram and Facebook posting |
| `PUBLIC_BASE_URL` | Public URL that serves `/media/files` (needed for Instagram) |
| `DATABASE_PATH`, `MEDIA_DIR`, `TZ` | Storage and time zone (`Europe/Berlin`) |
| `FRONTEND_ORIGIN` | Allowed browser origin and the link in the Telegram reminder |
| `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_USE_MOCKS` | Frontend only. Never put a secret in a `NEXT_PUBLIC_` variable |

## 13. Known limits

- Scheduling a post for later is not available: the API returns `501` and the app only offers **Post now**.
- The reminder fields `times_per_day` and `interval_hours` are sent by the Settings screen, but the backend contract
  does not have them yet, so they are not saved and the reminder job still sends one message per day.
- Image generation and edits take about 15 seconds each, so the app shows a wait hint.
- Accuracy of a poster edit cannot be guaranteed. The owner reviews every image before posting.
- Revision history is kept in the database, but the app only shows the latest version of each idea after a reload.

## 14. Repository layout

```
backend/app/        FastAPI app: routers, generator, image_gen, context_sources, meta, telegram, scheduler, db
backend/data/       synthetic café data, fixtures, photos (media and app.db are ignored by git)
backend/scripts/    seed_photos.py, reset_demo.sh, smoke.sh, generate_synthetic_sales.py
backend/tests/      pytest suite
frontend/src/       Next.js app: app/ (screens), components/, lib/ (api, types), mocks/
checks/             anti-slop checks that must pass before any pull request
slop-checker/       the quality kit this project follows (do not edit)
menu_images/, ppt/  demo menu pictures and the pitch material
```
