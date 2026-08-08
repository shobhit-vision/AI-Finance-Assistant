"""The actual function APScheduler calls when a job fires. Builds the
report fresh (never caches stale prices) and sends it via Telegram.
"""
from __future__ import annotations

import logging

from database.connection import get_session
from database.repositories import ScheduledJobRepository
from scheduler.report_builder import build_stock_report

logger = logging.getLogger("scheduler.jobs")


async def run_scheduled_report(job_db_id: int, chat_id: str, tickers: list[str], include_chart: bool) -> None:
    from telegram.bot import get_bot  # local import avoids circular import at module load

    try:
        report = build_stock_report(tickers, include_chart=include_chart)
        bot = get_bot()

        if report.chart_png:
            await bot.send_photo(
                chat_id=chat_id, photo=report.chart_png, caption=report.text, parse_mode="Markdown"
            )
        else:
            await bot.send_message(chat_id=chat_id, text=report.text, parse_mode="Markdown")

        with get_session() as session:
            ScheduledJobRepository.mark_run(session, job_db_id)

    except Exception:  # noqa: BLE001 — a job failure must never crash the scheduler thread
        logger.exception("Scheduled report job %s failed", job_db_id)
