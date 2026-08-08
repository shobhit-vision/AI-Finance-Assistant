"""Supervisor agent: understands intent and produces a structured routing
decision. Uses the fast model since this is classification, not deep
reasoning (section 34). Falls back to safe deterministic defaults if the
LLM is unavailable or unparseable, rather than failing the whole turn.
"""
from __future__ import annotations

import json

from graph.llm import get_fast_llm
from graph.state import AgentState, RoutingDecision

_SYSTEM_PROMPT = """You are the routing supervisor for a financial assistant.
Given the user's message, output ONLY a JSON object (no prose, no markdown
fences) matching this schema:

{
  "intent": "conversational|price_lookup|company_research|financial_analysis|
             filing_lookup|news_explanation|comparison|document_analysis|
             briefing_request|watchlist_management|schedule_request|other",
  "entities": ["TICKER_OR_COMPANY", ...],
  "requires_web": bool,
  "requires_financial_data": bool,
  "requires_filings": bool,
  "requires_document_analysis": bool,
  "required_agents": ["market"|"financial"|"research"|"filing"|"news"|"synthesis"|"scheduler", ...],
  "execution_order": [...same values as required_agents, in order...],
  "clarification_required": bool,
  "clarification_question": string or null
}

Rules:
- If the request is just conversation (greeting, thanks, small talk), set
  intent="conversational", all requires_* false, required_agents=[].
- If a company is named with no clear angle (e.g. "tell me about Apple"),
  set clarification_required=true and ask what aspect they want.
- Do not request tools/agents that aren't needed. Prefer the minimal set.
- "schedule_request" is for things like "send me a report every day at 8pm".
"""


def _fallback_decision(message: str) -> RoutingDecision:
    """Deterministic fallback used only if the LLM call fails entirely."""
    lowered = message.lower()
    if any(w in lowered for w in ("every day", "every night", "schedule", "8pm", "8 pm", "remind")):
        return RoutingDecision(
            intent="schedule_request",
            entities=[],
            requires_web=False,
            requires_financial_data=False,
            requires_filings=False,
            requires_document_analysis=False,
            required_agents=["scheduler"],
            execution_order=["scheduler"],
            clarification_required=False,
            clarification_question=None,
        )
    return RoutingDecision(
        intent="conversational",
        entities=[],
        requires_web=False,
        requires_financial_data=False,
        requires_filings=False,
        requires_document_analysis=False,
        required_agents=[],
        execution_order=[],
        clarification_required=False,
        clarification_question=None,
    )


def run_supervisor(state: AgentState) -> AgentState:
    message = state.get("current_message", "")

    from app.config import settings

    if not settings.groq_enabled:
        state["routing"] = _fallback_decision(message)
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
        decision: RoutingDecision = json.loads(raw)
        state["routing"] = decision
    except Exception as exc:  # noqa: BLE001 — never let routing crash the turn
        state.setdefault("errors", []).append(f"supervisor_parse_error: {exc}")
        state["routing"] = _fallback_decision(message)

    state["selected_agents"] = state["routing"].get("required_agents", [])
    return state
