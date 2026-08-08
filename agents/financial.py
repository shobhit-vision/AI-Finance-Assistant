"""Financial analysis agent: fundamentals, ratios, margins, valuation."""
from __future__ import annotations

from graph.state import AgentState, EvidenceItem
from tools.registry import registry


def run_financial_agent(state: AgentState) -> AgentState:
    entities = state.get("routing", {}).get("entities", [])
    tools = registry.by_capability("fundamentals")
    financial_data = dict(state.get("financial_data", {}))
    evidence: list[EvidenceItem] = list(state.get("research_evidence", []))

    if not tools:
        state.setdefault("errors", []).append("no fundamentals tool available")
        state["financial_data"] = financial_data
        return state

    tool = tools[0]
    for ticker in entities:
        result = tool.fn(ticker)
        financial_data[f"fundamentals:{ticker.upper()}"] = result
        evidence.append(
            EvidenceItem(
                claim=f"{ticker.upper()} fundamentals",
                source=result.get("source", tool.name),
                source_type="fundamentals",
                verified=result.get("verified", False),
                retrieved_at=result.get("retrieved_at", ""),
            )
        )

    state["financial_data"] = financial_data
    state["research_evidence"] = evidence
    return state
