"""Shared Telegram Bot instance. Kept separate from handlers so the
scheduler (which needs to push proactive messages) doesn't import the
whole application/webhook stack.
"""
from __future__ import annotations

from functools import lru_cache

from telegram import Bot

from app.config import settings


@lru_cache
def get_bot() -> Bot:
    return Bot(token=settings.telegram_bot_token)
