"""Telegram message helpers: chunking (Telegram caps messages at 4096
chars) and simple markdown escaping safety.
"""
from __future__ import annotations

_MAX_LEN = 4000  # leave headroom under Telegram's 4096 hard limit


def chunk_message(text: str) -> list[str]:
    if len(text) <= _MAX_LEN:
        return [text]

    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= _MAX_LEN:
            chunks.append(remaining)
            break
        split_at = remaining.rfind("\n", 0, _MAX_LEN)
        if split_at == -1:
            split_at = _MAX_LEN
        chunks.append(remaining[:split_at])
        remaining = remaining[split_at:].lstrip("\n")
    return chunks
