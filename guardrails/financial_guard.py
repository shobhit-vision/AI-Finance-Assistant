"""Financial guardrails: catches unsupported-certainty phrasing before a
response reaches the user. This is a deterministic safety net on top of
the synthesis agent's system prompt — prompts can be ignored by the model,
this cannot.
"""
from __future__ import annotations

import re

_FORBIDDEN_PATTERNS = [
    (r"\bguaranteed?\s+(return|profit|gain)s?\b", "guaranteed returns claim"),
    (r"\bwill\s+definitely\s+(rise|fall|go up|go down)\b", "unsupported certainty"),
    (r"\bcan'?t\s+lose\b", "unsupported certainty"),
    (r"\brisk[-\s]?free\b", "risk-free claim"),
]

_SOFTENERS = {
    "will definitely rise": "may rise, based on available data",
    "will definitely fall": "may fall, based on available data",
    "guaranteed": "potential",
    "risk-free": "lower-risk relative to alternatives (not risk-free)",
}


def flag_unsupported_claims(text: str) -> list[str]:
    lowered = text.lower()
    return [label for pattern, label in _FORBIDDEN_PATTERNS if re.search(pattern, lowered)]


def soften_response(text: str) -> str:
    """Best-effort deterministic softening; if a forbidden pattern remains
    after softening, the caller should prepend an uncertainty disclaimer
    rather than send unmodified overconfident text."""
    result = text
    for phrase, replacement in _SOFTENERS.items():
        result = re.sub(re.escape(phrase), replacement, result, flags=re.IGNORECASE)
    return result


def enforce(text: str) -> str:
    flags = flag_unsupported_claims(text)
    if not flags:
        return text
    softened = soften_response(text)
    if flag_unsupported_claims(softened):
        softened += "\n\n⚠️ Note: this reflects analysis of available data, not a guarantee of future performance."
    return softened
