"""Telegram webhook receiver. Validates the secret token header Telegram
sends (set via setWebhook secret_token) before processing anything.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Header, HTTPException, Request

from app.config import settings
from telegram.handlers import handle_text_message
from telegram.media import handle_document_message, handle_voice_message

logger = logging.getLogger("api.webhook")
router = APIRouter()


@router.post("/webhook/telegram")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict:
    if x_telegram_bot_api_secret_token != settings.telegram_webhook_secret:
        raise HTTPException(status_code=401, detail="invalid webhook secret")

    payload = await request.json()
    message = payload.get("message") or payload.get("edited_message")
    if not message:
        return {"ok": True}  # ignore non-message updates (reactions, etc.)

    chat_id = str(message["chat"]["id"])
    display_name = message["chat"].get("first_name", "")

    from telegram.bot import get_bot

    bot = get_bot()

    try:
        if "voice" in message:
            reply = await handle_voice_message(message["voice"])
            await bot.send_message(chat_id=chat_id, text=reply)
        elif "document" in message or "photo" in message:
            reply = await handle_document_message(message)
            await bot.send_message(chat_id=chat_id, text=reply)
        elif "text" in message:
            reply_text, chart_png = await handle_text_message(chat_id, message["text"], display_name)
            if chart_png:
                await bot.send_photo(chat_id=chat_id, photo=chart_png, caption=reply_text[:1024])
            else:
                from telegram.messages import chunk_message

                for chunk in chunk_message(reply_text):
                    await bot.send_message(chat_id=chat_id, text=chunk)
        else:
            await bot.send_message(chat_id=chat_id, text="I can only handle text, voice, and documents right now.")
    except Exception:  # noqa: BLE001 — webhook must always return 200 to Telegram
        logger.exception("Failed to handle update for chat %s", chat_id)
        try:
            await bot.send_message(
                chat_id=chat_id,
                text="Something went wrong on my end processing that. Please try again in a moment.",
            )
        except Exception:  # noqa: BLE001
            pass

    return {"ok": True}
