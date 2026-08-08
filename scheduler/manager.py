"""High-level scheduling operations used by the Telegram handler layer.
Keeps the database row and the live APScheduler job in sync so cancel/
reschedule always take effect immediately.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from database.models import ScheduledJob
from database.repositories import ScheduledJobRepository
from scheduler import scheduler_service
from scheduler.jobs import run_scheduled_report


def create_job(
    session: Session,
    user_id: int,
    telegram_chat_id: str,
    tickers: list[str],
    hour: int,
    minute: int,
    include_chart: bool = True,
    recurrence: str = "daily",
) -> ScheduledJob:
    apscheduler_job_id = scheduler_service.new_job_id()
    job = ScheduledJobRepository.create(
        session,
        user_id=user_id,
        telegram_chat_id=telegram_chat_id,
        tickers=tickers,
        hour=hour,
        minute=minute,
        apscheduler_job_id=apscheduler_job_id,
        recurrence=recurrence,
        include_chart=include_chart,
    )
    session.flush()  # ensure job.id is populated before we close over it

    scheduler_service.schedule_daily(
        apscheduler_job_id,
        hour,
        minute,
        run_scheduled_report,
        job_db_id=job.id,
        chat_id=telegram_chat_id,
        tickers=tickers,
        include_chart=include_chart,
    )
    return job


def cancel_job(session: Session, job_id: int, user_id: int) -> ScheduledJob | None:
    job = ScheduledJobRepository.cancel(session, job_id, user_id)
    if job:
        scheduler_service.cancel_job(job.apscheduler_job_id)
    return job


def reschedule_job(session: Session, job_id: int, user_id: int, hour: int, minute: int) -> ScheduledJob | None:
    job = ScheduledJobRepository.reschedule(session, job_id, user_id, hour, minute)
    if job:
        ok = scheduler_service.reschedule_daily(job.apscheduler_job_id, hour, minute)
        if not ok:
            # job vanished from the live scheduler (e.g. after a restart) — recreate it
            scheduler_service.schedule_daily(
                job.apscheduler_job_id,
                hour,
                minute,
                run_scheduled_report,
                job_db_id=job.id,
                chat_id=job.telegram_chat_id,
                tickers=job.tickers.split(","),
                include_chart=job.include_chart,
            )
    return job


def list_jobs(session: Session, user_id: int) -> list[ScheduledJob]:
    return ScheduledJobRepository.list_for_user(session, user_id, active_only=True)


def restore_all_active_jobs(session: Session) -> int:
    """Call on app startup: re-registers every active DB job with a fresh
    APScheduler instance (APScheduler jobs don't survive a process restart
    unless using a persistent jobstore, which is a documented upgrade path
    rather than a default here to keep the stack simple per section 52)."""
    count = 0
    for job in ScheduledJobRepository.get_all_active(session):
        scheduler_service.schedule_daily(
            job.apscheduler_job_id,
            job.hour,
            job.minute,
            run_scheduled_report,
            job_db_id=job.id,
            chat_id=job.telegram_chat_id,
            tickers=job.tickers.split(","),
            include_chart=job.include_chart,
        )
        count += 1
    return count
