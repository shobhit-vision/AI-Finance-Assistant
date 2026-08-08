"""FastAPI application entry point. Boots DB, scheduler, and routes."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.health import router as health_router
from api.webhook import router as webhook_router
from database.connection import get_session, init_db
from observability.logging import configure_logging
from scheduler import scheduler_service
from scheduler.manager import restore_all_active_jobs

logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    init_db()
    scheduler_service.start()
    with get_session() as session:
        restored = restore_all_active_jobs(session)
    logger.info("Startup complete — restored %d active scheduled job(s)", restored)
    yield
    logger.info("Shutting down")


app = FastAPI(title="Agentic Financial Assistant", lifespan=lifespan)
app.include_router(health_router)
app.include_router(webhook_router)
