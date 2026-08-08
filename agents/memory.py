"""Memory agent: decides IGNORE/CREATE/UPDATE/DELETE for candidate facts.
Runs after synthesis on the completed turn, not before — decisions should
reflect what actually happened in the conversation.
"""
from __future__ import annotations

import json

from agents.safety import contains_secret
from graph.llm import get_fast_llm
from graph.state import AgentState

_SYSTEM_PROMPT = """You decide what a financial assistant should remember
about a user from one turn of conversation. Output ONLY a JSON array (no
prose) of objects: {"action": "CREATE|UPDATE|DELETE|IGNORE", "category":
"financial_interest|watchlist|industry_interest|communication_preference|
briefing_preference|workflow", "content": "short factual statement"}.

Only propose CREATE/UPDATE for information that is:
- Explicitly stated by the user (not inferred from a single question)
- Stable (not a one-off request)
- Useful for future turns

Never propose remembering secrets, passwords, API keys, or financial
account details. If nothing is worth remembering, return [].
"""


def run_memory_agent(state: AgentState) -> AgentState:
    message = state.get("current_message", "")

    if contains_secret(message):
        state["memory_candidates"] = []
        return state

    from app.config import settings

    if not settings.groq_enabled:
        state["memory_candidates"] = []
        return state

    try:
        llm = get_fast_llm()
        response = llm.invoke(
            [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ]
        )
        raw = response.content.strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        candidates = json.loads(raw)
        # Defense in depth: never persist a candidate that itself contains
        # secret-shaped text, even if the LLM proposed it.
        safe_candidates = [c for c in candidates if not contains_secret(str(c.get("content", "")))]
        state["memory_candidates"] = safe_candidates
    except Exception as exc:  # noqa: BLE001
        state.setdefault("errors", []).append(f"memory_agent_error: {exc}")
        state["memory_candidates"] = []

    return state


def apply_memory_candidates(session, user_id: int, candidates: list[dict]) -> None:
    """Persist CREATE candidates; UPDATE/DELETE are handled conservatively —
    only CREATE is auto-applied here, UPDATE/DELETE require the existing
    record to be resolved by category+similar content (kept simple by
    design; a production system would add embedding-based matching)."""
    from database.repositories import MemoryRepository

    for c in candidates:
        action = c.get("action")
        if action == "CREATE":
            MemoryRepository.create(
                session,
                user_id=user_id,
                category=c.get("category", "other"),
                content=c.get("content", ""),
            )
