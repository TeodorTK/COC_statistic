from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.sync import run_sync
from app.web import router as web_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()


def _scheduled_sync() -> None:
    db = SessionLocal()
    try:
        run_sync(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Path("data").mkdir(exist_ok=True)
    init_db()

    # Sync la pornire (nu blochează dacă lipsește cheia)
    _scheduled_sync()

    minutes = max(1, settings.sync_interval_minutes)
    scheduler.add_job(_scheduled_sync, "interval", minutes=minutes, id="coc_sync", replace_existing=True)
    scheduler.start()
    logger.info("Scheduler pornit: sync la fiecare %s minute", minutes)

    yield

    scheduler.shutdown(wait=False)


app = FastAPI(title="COC Stats", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(web_router)
