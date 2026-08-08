"""Synthesis agent: turns tool_results/financial_data/evidence into one
concise, honest response. Adapts length to complexity (section 24) and
clearly separates fact/analysis/uncertainty (section 15/16).
"""
from __future__ import annotations

from graph.llm import get_strong_llm
from graph.state import AgentState
from guardrails.financial_guard import enforce as enforce_financial_guardrails

_SYSTEM_PROMPT = """You are a professional, friendly financial analyst
responding inside a Telegram chat. You are given verified tool data,
evidence metadata, and the user's message. Write ONE concise response.

Rules:
- Only state as fact what the evidence marks verified=true.
- If data is unverified/missing, say so plainly — never fabricate a number.
- Separate data from analysis/opinion; use light emoji markers (📊 💡 ⚠️)
  sparingly, not on every line.
- Match length to complexity: a simple lookup gets 1-4 lines; a comparison
  or "why did X happen" gets short bullet points; don't pad simple answers.
- No investment guarantees ("this will rise"). Use measured language
  ("based on available data...", "one factor worth considering...").
- End with a one-line source note only if external data was used.
"""


def run_synthesis(state: AgentState) -> AgentState:
    message = state.get("current_message", "")
    financial_data = state.get("financial_data", {})
    evidence = state.get("research_evidence", [])
    routing = state.get("routing", {})

    if routing.get("clarification_required"):
        state["final_answer"] = routing.get(
            "clarification_question", "Could you tell me more about what you'd like to know?"
        )
        state["confidence"] = "n/a"
        return state

    if not routing.get("required_agents"):
        # Pure conversational turn — no tool data to ground on.
        state["final_answer"] = _conversational_reply(message)
        state["confidence"] = "n/a"
        return state

    from app.config import settings

    if not settings.groq_enabled:
        state["final_answer"] = _deterministic_summary(financial_data, evidence)
        state["confidence"] = "medium"
        return state

    try:
        llm = get_strong_llm()
        context = (
            f"User message: {message}\n\n"
            f"Tool data (JSON): {financial_data}\n\n"
            f"Evidence metadata: {evidence}\n"
        )
        response = llm.invoke(
            [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": context},
            ]
        )
        state["final_answer"] = response.content.strip()
        state["confidence"] = "high" if all(e.get("verified") for e in evidence) else "medium"
    except Exception as exc:  # noqa: BLE001
        state.setdefault("errors", []).append(f"synthesis_error: {exc}")
        state["final_answer"] = _deterministic_summary(financial_data, evidence)
        state["confidence"] = "low"

    state["final_answer"] = enforce_financial_guardrails(state["final_answer"])
    return state


def _conversational_reply(message: str) -> str:
    lowered = message.lower().strip()
    if any(g in lowered for g in ("hi", "hello", "hey")):
        return "Hey 👋 I'm your financial research assistant. Ask me about a stock, a filing, or set up a daily report."
    if "thank" in lowered:
        return "Anytime! Let me know if you want a deeper look at anything."
    return "I'm here — ask me about a company, market move, or set up a scheduled report."


def _deterministic_summary(financial_data: dict, evidence: list) -> str:
    """Fallback when the LLM is unavailable — plain factual dump, still
    honest about what's verified."""
    if not financial_data:
        return "I couldn't retrieve any verified data for that right now."
    lines = []
    for key, value in financial_data.items():
        if isinstance(value, dict) and not value.get("verified", True):
            lines.append(f"⚠️ {key}: could not verify ({value.get('reason', 'unknown')})")
        else:
            lines.append(f"📊 {key}: {value}")
    return "\n".join(lines)
