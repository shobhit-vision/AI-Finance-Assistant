"""Assembles the multi-agent LangGraph. This is the only place node wiring
happens — agents themselves stay decoupled from graph structure.
"""
from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, StateGraph

from agents.filing import run_filing_agent
from agents.financial import run_financial_agent
from agents.market import run_market_agent
from agents.memory import run_memory_agent
from agents.news import run_news_agent
from agents.safety import run_input_guard
from agents.supervisor import run_supervisor
from agents.synthesis import run_synthesis
from graph.router import mark_agent_complete, route_after_input_guard, route_after_supervisor, next_agent
from graph.state import AgentState
from scheduler.agent import run_scheduler_agent


def _wrap(agent_key: str, fn):
    def node(state: AgentState) -> AgentState:
        state = fn(state)
        return mark_agent_complete(state, agent_key)

    return node


@lru_cache
def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("input_guard", run_input_guard)
    graph.add_node("supervisor", run_supervisor)
    graph.add_node("market_agent", _wrap("market", run_market_agent))
    graph.add_node("financial_agent", _wrap("financial", run_financial_agent))
    graph.add_node("filing_agent", _wrap("filing", run_filing_agent))
    graph.add_node("news_agent", _wrap("news", run_news_agent))
    graph.add_node("scheduler_agent", _wrap("scheduler", run_scheduler_agent))
    graph.add_node("synthesis", run_synthesis)
    graph.add_node("memory", run_memory_agent)

    graph.set_entry_point("input_guard")

    graph.add_conditional_edges(
        "input_guard", route_after_input_guard, {"supervisor": "supervisor", "synthesis": "synthesis"}
    )
    graph.add_conditional_edges(
        "supervisor",
        route_after_supervisor,
        {
            "market_agent": "market_agent",
            "financial_agent": "financial_agent",
            "filing_agent": "filing_agent",
            "news_agent": "news_agent",
            "scheduler_agent": "scheduler_agent",
            "synthesis": "synthesis",
        },
    )

    for node_name in ("market_agent", "financial_agent", "filing_agent", "news_agent", "scheduler_agent"):
        graph.add_conditional_edges(
            node_name,
            next_agent,
            {
                "market_agent": "market_agent",
                "financial_agent": "financial_agent",
                "filing_agent": "filing_agent",
                "news_agent": "news_agent",
                "scheduler_agent": "scheduler_agent",
                "synthesis": "synthesis",
            },
        )

    graph.add_edge("synthesis", "memory")
    graph.add_edge("memory", END)

    return graph.compile()


def run_turn(initial_state: AgentState) -> AgentState:
    compiled = build_graph()
    initial_state.setdefault("step_count", 0)
    initial_state.setdefault("execution_metadata", {"completed_agents": []})
    initial_state.setdefault("errors", [])
    result = compiled.invoke(initial_state, config={"recursion_limit": 25})
    return result
