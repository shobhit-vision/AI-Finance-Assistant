"""Conditional routing helpers used as LangGraph conditional edges. The
supervisor decides *which* agents run and in what order; these functions
walk that plan step by step so we don't hardcode a fixed pipeline.
"""
from __future__ import annotations

from graph.state import AgentState

_AGENT_NODE_NAMES = {
    "market": "market_agent",
    "financial": "financial_agent",
    "filing": "filing_agent",
    "news": "news_agent",
    "scheduler": "scheduler_agent",
}


def next_agent(state: AgentState) -> str:
    """Return the next node name to execute, or 'synthesis' when the plan
    is exhausted. Bounded by max_agent_steps to prevent runaway loops
    (section 33)."""
    from app.config import settings

    step = state.get("step_count", 0)
    if step >= settings.max_agent_steps:
        return "synthesis"

    execution_order = state.get("routing", {}).get("execution_order", [])
    done = state.get("execution_metadata", {}).get("completed_agents", [])

    for agent_key in execution_order:
        if agent_key in done:
            continue
        node = _AGENT_NODE_NAMES.get(agent_key)
        if node:
            return node

    return "synthesis"


def mark_agent_complete(state: AgentState, agent_key: str) -> AgentState:
    meta = dict(state.get("execution_metadata", {}))
    completed = list(meta.get("completed_agents", []))
    completed.append(agent_key)
    meta["completed_agents"] = completed
    state["execution_metadata"] = meta
    state["step_count"] = state.get("step_count", 0) + 1
    return state


def route_after_input_guard(state: AgentState) -> str:
    if state.get("blocked"):
        return "synthesis"
    return "supervisor"


def route_after_supervisor(state: AgentState) -> str:
    if state.get("routing", {}).get("clarification_required"):
        return "synthesis"
    return next_agent(state)
