# Frontend (Team C, owner P5)

Next.js web app for the café owner: today's suggestions, settings, posts and comments.
Project rules, API contract and work split are in the root `CLAUDE.md`.

```bash
cp .env.local.example .env.local   # NEXT_PUBLIC_USE_MOCKS=true works without the backend
npm install
npm run dev                        # http://localhost:3000
```

- `src/lib/types.ts` mirrors `backend/app/schemas.py`. Update both together.
- `src/lib/api.ts` is the only place that talks to the backend.
- `src/mocks/` are copies of `backend/data/fixtures/`.
