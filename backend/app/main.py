"""FastAPI app. Owner: P1 (Team B).

Run: cd backend && uvicorn app.main:app --reload --port 8000   (docs at /docs)
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db, scheduler
from app.config import get_config
from app.routers import comments, context, media, posts, settings, suggestions


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="TheCodeFathers API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[get_config().frontend_origin],
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (settings, media, context, suggestions, posts, comments):
    app.include_router(r.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
