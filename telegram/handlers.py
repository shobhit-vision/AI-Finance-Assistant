"""Core message handling. Every incoming text message goes through the
LangGraph turn; if the turn resolved a scheduling action, this layer
performs the actual DB/APScheduler mutation and confirms in plain language.
"""
from __future__ import annotations

import logging

from database.connection import get_session
from database.models import ScheduledJob
from database.repositories import ScheduledJobRepository, UserRepository
from graph.graph import run_turn
from graph.state import AgentState
from scheduler import manager as scheduler_manager

logger = logging.getLogger("telegram.handlers")


async def handle_text_message(telegram_chat_id: str, text: str, display_name: str = "") -> tuple[str, bytes | None]:
    """Returns (reply_text, optional_chart_png)."""
    with get_session() as session:
        user = UserRepository.get_or_create(session, telegram_chat_id, display_name)
        user_id = user.id

    state: AgentState = {
        "user_id": user_id,
        "telegram_chat_id": telegram_chat_id,
        "current_message": text,
        "input_type": "text",
        "conversation_context": [],
        "relevant_memory": [],
    }

    result = run_turn(state)

    schedule_action = result.get("financial_data", {}).get("schedule_action")
    if schedule_action and result.get("routing", {}).get("intent") == "schedule_request":
        reply = await _apply_schedule_action(user_id, telegram_chat_id, schedule_action)
        return reply, None

    # Persist any memory candidates from this turn
    candidates = result.get("memory_candidates", [])
    if candidates:
        from agents.memory import apply_memory_candidates

        with get_session() as session:
            apply_memory_candidates(session, user_id, candidates)

    chart_png = None
    if "report_chart" in result.get("financial_data", {}):
        chart_png = result["financial_data"]["report_chart"]

    return result.get("final_answer", "I couldn't process that — could you rephrase?"), chart_png


async def _apply_schedule_action(user_id: int, chat_id: str, action: dict) -> str:
    kind = action.get("action")

    if kind == "create":
        tickers = action.get("tickers") or []
        hour = action.get("hour_24")
        minute = action.get("minute") or 0
        if not tickers or hour is None:
            return (
                "I can set that up — which ticker(s) should I report on, and what time "
                "each day? e.g. \"NVDA and AAPL every day at 8pm\"."
            )
        with get_session() as session:
            job = scheduler_manager.create_job(
                session, user_id=user_id, telegram_chat_id=chat_id, tickers=tickers, hour=hour, minute=minute
            )
            job_id = job.id
        return (
            f"✅ Scheduled! I'll send a {'/'.join(t.upper() for t in tickers)} report "
            f"every day at {hour:02d}:{minute:02d} ({_tz_label()}). "
            f"(job #{job_id} — say \"cancel my {hour}:{minute:02d} report\" anytime to stop it, "
            f"or \"move it to Xpm\" to reschedule.)"
        )

    if kind == "list":
        with get_session() as session:
            jobs = scheduler_manager.list_jobs(session, user_id)
        if not jobs:
            return "You don't have any scheduled reports right now."
        lines = [
            f"#{j.id}: {j.tickers} every day at {j.hour:02d}:{j.minute:02d}" for j in jobs
        ]
        return "📋 Your scheduled reports:\n" + "\n".join(lines)

    if kind == "cancel":
        target = await _resolve_target_job(user_id, action.get("target_hint"))
        if not target:
            return "I couldn't tell which scheduled report you mean — could you say the time, e.g. \"cancel my 8pm report\"?"
        with get_session() as session:
            scheduler_manager.cancel_job(session, target.id, user_id)
        return f"🛑 Cancelled the {target.tickers} report at {target.hour:02d}:{target.minute:02d}."

    if kind == "reschedule":
        target = await _resolve_target_job(user_id, action.get("target_hint"))
        hour, minute = action.get("hour_24"), action.get("minute") or 0
        if not target or hour is None:
            return "I couldn't tell which report to move or what the new time is — could you say both, e.g. \"move my NVDA report to 9pm\"?"
        with get_session() as session:
            scheduler_manager.reschedule_job(session, target.id, user_id, hour, minute)
        return f"🔁 Moved the {target.tickers} report to {hour:02d}:{minute:02d} daily."

    return "I can create, cancel, reschedule, or list your scheduled reports — what would you like?"


async def _resolve_target_job(user_id: int, hint: str | None) -> ScheduledJob | None:
    """Best-effort match of a natural-language hint (e.g. '8pm report',
    'nvda report') to one active job. Deterministic, not LLM-based —
    matching a destructive action's target should be predictable."""
    with get_session() as session:
        jobs = ScheduledJobRepository.list_for_user(session, user_id, active_only=True)

    if not jobs:
        return None
    if len(jobs) == 1:
        return jobs[0]
    if not hint:
        return None

    hint_lower = hint.lower()
    for job in jobs:
        time_str = f"{job.hour:02d}:{job.minute:02d}"
        if time_str in hint_lower or job.tickers.lower() in hint_lower:
            return job
        # loose "8pm" style matching
        hour12 = job.hour % 12 or 12
        suffix = "pm" if job.hour >= 12 else "am"
        if f"{hour12}{suffix}" in hint_lower.replace(" ", ""):
            return job
    return None


def _tz_label() -> str:
    from app.config import settings

    return settings.scheduler_timezone
