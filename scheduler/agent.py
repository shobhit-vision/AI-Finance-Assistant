"""Scheduler agent: understands natural-language scheduling requests
("send me NVDA report every day at 8pm", "cancel my 8pm report", "move it
to 9pm") and turns them into structured actions. No slash commands —
this is pure conversational parsing (section 26).
"""
from __future__ import annotations

import json

from graph.llm import get_fast_llm
from graph.state import AgentState

_SYSTEM_PROMPT = """You parse a user's natural-language request about
scheduled financial reports. Output ONLY JSON (no prose):

{
  "action": "create|cancel|reschedule|list",
  "tickers": ["NVDA", ...],       // empty if not creating
  "hour_24": 20,                  // 24-hour clock, null if not applicable
  "minute": 0,
  "recurrence": "daily|once",
  "target_hint": "text identifying which existing job, e.g. '8pm report', or null"
}

Examples:
"send me NVDA report every day at 8pm" ->
  {"action":"create","tickers":["NVDA"],"hour_24":20,"minute":0,"recurrence":"daily","target_hint":null}
"cancel my 8pm report" ->
  {"action":"cancel","tickers":[],"hour_24":null,"minute":null,"recurrence":null,"target_hint":"8pm report"}
"move my nvda report to 9:30pm" ->
  {"action":"reschedule","tickers":["NVDA"],"hour_24":21,"minute":30,"recurrence":null,"target_hint":"nvda report"}
"what reports do I have scheduled" ->
  {"action":"list","tickers":[],"hour_24":null,"minute":null,"recurrence":null,"target_hint":null}
"""


def parse_schedule_request(message: str) -> dict:
    from app.config import settings

    if not settings.groq_enabled:
        return {"action": "list", "tickers": [], "hour_24": None, "minute": None,
                "recurrence": None, "target_hint": None}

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
        return json.loads(raw)
    except Exception:  # noqa: BLE001
        return {"action": "list", "tickers": [], "hour_24": None, "minute": None,
                "recurrence": None, "target_hint": None}


def run_scheduler_agent(state: AgentState) -> AgentState:
    """Populates financial_data['schedule_action'] with the parsed intent.
    Actual DB/APScheduler mutation happens in telegram/handlers.py, which
    has access to the live scheduler instance and can confirm with the
    user before committing changes (destructive actions require care)."""
    message = state.get("current_message", "")
    parsed = parse_schedule_request(message)

    financial_data = dict(state.get("financial_data", {}))
    financial_data["schedule_action"] = parsed
    state["financial_data"] = financial_data
    return state
