"""Repository layer. Every query here is scoped by user_id/chat_id — never
expose a raw cross-user query from this module.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import Memory, ScheduledJob, User, Watchlist


class UserRepository:
    @staticmethod
    def get_or_create(session: Session, telegram_chat_id: str, display_name: str = "") -> User:
        user = session.scalar(select(User).where(User.telegram_chat_id == telegram_chat_id))
        if user:
            return user
        user = User(telegram_chat_id=telegram_chat_id, display_name=display_name)
        session.add(user)
        session.flush()
        return user


class WatchlistRepository:
    @staticmethod
    def add(session: Session, user_id: int, ticker: str) -> Watchlist:
        existing = session.scalar(
            select(Watchlist).where(Watchlist.user_id == user_id, Watchlist.ticker == ticker)
        )
        if existing:
            return existing
        item = Watchlist(user_id=user_id, ticker=ticker.upper())
        session.add(item)
        session.flush()
        return item

    @staticmethod
    def list_for_user(session: Session, user_id: int) -> list[Watchlist]:
        return list(session.scalars(select(Watchlist).where(Watchlist.user_id == user_id)))

    @staticmethod
    def remove(session: Session, user_id: int, ticker: str) -> bool:
        item = session.scalar(
            select(Watchlist).where(Watchlist.user_id == user_id, Watchlist.ticker == ticker.upper())
        )
        if not item:
            return False
        session.delete(item)
        return True


class ScheduledJobRepository:
    @staticmethod
    def create(
        session: Session,
        user_id: int,
        telegram_chat_id: str,
        tickers: list[str],
        hour: int,
        minute: int,
        apscheduler_job_id: str,
        recurrence: str = "daily",
        include_chart: bool = True,
    ) -> ScheduledJob:
        job = ScheduledJob(
            user_id=user_id,
            telegram_chat_id=telegram_chat_id,
            tickers=",".join(t.upper() for t in tickers),
            hour=hour,
            minute=minute,
            recurrence=recurrence,
            include_chart=include_chart,
            apscheduler_job_id=apscheduler_job_id,
        )
        session.add(job)
        session.flush()
        return job

    @staticmethod
    def list_for_user(session: Session, user_id: int, active_only: bool = True) -> list[ScheduledJob]:
        stmt = select(ScheduledJob).where(ScheduledJob.user_id == user_id)
        if active_only:
            stmt = stmt.where(ScheduledJob.status == "active")
        return list(session.scalars(stmt))

    @staticmethod
    def get(session: Session, job_id: int, user_id: int) -> ScheduledJob | None:
        return session.scalar(
            select(ScheduledJob).where(ScheduledJob.id == job_id, ScheduledJob.user_id == user_id)
        )

    @staticmethod
    def get_all_active(session: Session) -> list[ScheduledJob]:
        return list(session.scalars(select(ScheduledJob).where(ScheduledJob.status == "active")))

    @staticmethod
    def cancel(session: Session, job_id: int, user_id: int) -> ScheduledJob | None:
        job = ScheduledJobRepository.get(session, job_id, user_id)
        if job:
            job.status = "cancelled"
        return job

    @staticmethod
    def reschedule(session: Session, job_id: int, user_id: int, hour: int, minute: int) -> ScheduledJob | None:
        job = ScheduledJobRepository.get(session, job_id, user_id)
        if job:
            job.hour = hour
            job.minute = minute
        return job

    @staticmethod
    def mark_run(session: Session, job_id: int) -> None:
        job = session.get(ScheduledJob, job_id)
        if job:
            job.last_run_at = dt.datetime.utcnow()


class MemoryRepository:
    @staticmethod
    def create(session: Session, user_id: int, category: str, content: str, confidence: str = "medium") -> Memory:
        mem = Memory(user_id=user_id, category=category, content=content, confidence=confidence)
        session.add(mem)
        session.flush()
        return mem

    @staticmethod
    def list_active(session: Session, user_id: int, category: str | None = None) -> list[Memory]:
        stmt = select(Memory).where(Memory.user_id == user_id, Memory.status == "active")
        if category:
            stmt = stmt.where(Memory.category == category)
        return list(session.scalars(stmt))

    @staticmethod
    def delete(session: Session, memory_id: int, user_id: int) -> bool:
        mem = session.scalar(select(Memory).where(Memory.id == memory_id, Memory.user_id == user_id))
        if not mem:
            return False
        mem.status = "deleted"
        return True
