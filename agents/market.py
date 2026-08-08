"""Market agent: fetches live price/movement data via the tool registry.
Chooses the most reliable enabled tool for the capability rather than
hardcoding a single provider.
"""
from __future__ import annotations

from graph.state import AgentState, EvidenceItem
from tools.registry import registry


def run_market_agent(state: AgentState) -> AgentState:
    entities = state.get("routing", {}).get("entities", [])
    tools = registry.by_capability("market_prices")
    financial_data = dict(state.get("financial_data", {}))
    evidence: list[EvidenceItem] = list(state.get("research_evidence", []))

    if not tools:
        state.setdefault("errors", []).append("no market_prices tool available")
        state["financial_data"] = financial_data
        return state

    tool = tools[0]
    for ticker in entities:
        result = tool.fn(ticker)
        financial_data[f"quote:{ticker.upper()}"] = result
        evidence.append(
            EvidenceItem(
                claim=f"{ticker.upper()} price data",
                source=result.get("source", tool.name),
                source_type="market_data",
                verified=result.get("verified", False),
                retrieved_at=result.get("retrieved_at", ""),
            )
        )

    state["financial_data"] = financial_data
    state["research_evidence"] = evidence
    return state
