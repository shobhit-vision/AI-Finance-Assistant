"""APScheduler wrapper. This is the ONLY module that touches the live
scheduler instance — DB state and scheduler state are kept in sync here so
"cancel"/"reschedule" always affect the real running job, not just the
database row (a common source of silent bugs in scheduling systems).
"""
from __future__ import annotations

import uuid
from typing import Awaitable, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from app.config import settings

_scheduler = AsyncIOScheduler(timezone=settings.scheduler_timezone)
_started = False


def start() -> None:
    global _started
    if not _started:
        _scheduler.start()
        _started = True


def new_job_id() -> str:
    return f"job-{uuid.uuid4().hex[:12]}"


def schedule_daily(job_id: str, hour: int, minute: int, func: Callable[..., Awaitable[None]], **kwargs) -> None:
    _scheduler.add_job(
        func,
        trigger=CronTrigger(hour=hour, minute=minute, timezone=settings.scheduler_timezone),
        id=job_id,
        kwargs=kwargs,
        replace_existing=True,
        misfire_grace_time=300,
    )


def schedule_once(job_id: str, run_date, func: Callable[..., Awaitable[None]], **kwargs) -> None:
    _scheduler.add_job(
        func,
        trigger=DateTrigger(run_date=run_date, timezone=settings.scheduler_timezone),
        id=job_id,
        kwargs=kwargs,
        replace_existing=True,
    )


def cancel_job(job_id: str) -> bool:
    try:
        _scheduler.remove_job(job_id)
        return True
    except Exception:  # noqa: BLE001 — job may already be gone; treat as success
        return False


def reschedule_daily(job_id: str, hour: int, minute: int) -> bool:
    try:
        _scheduler.reschedule_job(
            job_id, trigger=CronTrigger(hour=hour, minute=minute, timezone=settings.scheduler_timezone)
        )
        return True
    except Exception:  # noqa: BLE001
        return False


def job_exists(job_id: str) -> bool:
    return _scheduler.get_job(job_id) is not None
