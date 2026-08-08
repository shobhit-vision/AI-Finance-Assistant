"""Deterministic memory policy checks — cheap filters applied before/after
the LLM-based memory agent decision (agents/memory.py), so a bad LLM
output can't slip an unwanted memory through.
"""
from __future__ import annotations

import datetime as dt

_ALLOWED_CATEGORIES = {
    "financial_interest",
    "watchlist",
    "industry_interest",
    "communication_preference",
    "briefing_preference",
    "workflow",
    "recurring_task",
    "research_interest",
}

_DEFAULT_EXPIRY_DAYS = {
    "financial_interest": 180,
    "industry_interest": 180,
    "communication_preference": 365,
    "briefing_preference": 365,
    "watchlist": None,  # persists until explicitly removed
    "recurring_task": None,
    "research_interest": 90,
    "workflow": 180,
}


def is_valid_category(category: str) -> bool:
    return category in _ALLOWED_CATEGORIES


def default_expiry(category: str) -> dt.datetime | None:
    days = _DEFAULT_EXPIRY_DAYS.get(category)
    if days is None:
        return None
    return dt.datetime.utcnow() + dt.timedelta(days=days)


def passes_usefulness_test(content: str) -> bool:
    """Minimal heuristic gate: reject empty/near-empty or clearly one-off
    phrasing (LLM already filters most of this; this is a cheap backstop)."""
    if not content or len(content.strip()) < 4:
        return False
    one_off_markers = ("today", "right now", "just this once")
    lowered = content.lower()
    return not any(marker in lowered for marker in one_off_markers)
