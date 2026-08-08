"""Voice/image/document input handling.

STATUS: Phase 7 in the build plan — not yet implemented in this pass.
Wired here as an explicit, honest stub rather than silently dropping
media messages, so the failure mode is a clear user-facing message
instead of a hang or crash.

Planned pipeline (see master spec sections 27-28):
  Telegram voice -> Whisper transcription -> normal text pipeline
  Telegram image/doc -> extraction -> chunk -> retrieve -> analyze
"""
from __future__ import annotations


async def handle_voice_message(*_args, **_kwargs) -> str:
    return (
        "🎙️ Voice messages aren't wired up yet in this build — that's Phase 7 "
        "(Whisper transcription). For now, could you type your question?"
    )


async def handle_document_message(*_args, **_kwargs) -> str:
    return (
        "📄 Document analysis isn't wired up yet in this build — that's Phase 7. "
        "For now, could you describe what you'd like to know in text?"
    )
