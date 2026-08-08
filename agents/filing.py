"""SEC/Filing agent: recent filings via SEC EDGAR."""
from __future__ import annotations

from graph.state import AgentState, EvidenceItem
from tools.registry import registry


def run_filing_agent(state: AgentState) -> AgentState:
    entities = state.get("routing", {}).get("entities", [])
    tools = registry.by_capability("filings")
    financial_data = dict(state.get("financial_data", {}))
    evidence: list[EvidenceItem] = list(state.get("research_evidence", []))

    if not tools:
        state.setdefault("errors", []).append(
            "SEC EDGAR unavailable (SEC_USER_AGENT not configured)"
        )
        state["financial_data"] = financial_data
        return state

    tool = tools[0]
    for ticker in entities:
        result = tool.fn(ticker)
        financial_data[f"filings:{ticker.upper()}"] = result
        evidence.append(
            EvidenceItem(
                claim=f"{ticker.upper()} recent SEC filings",
                source=result.get("source", tool.name),
                source_type="filing",
                verified=result.get("verified", False),
                retrieved_at=result.get("retrieved_at", ""),
            )
        )

    state["financial_data"] = financial_data
    state["research_evidence"] = evidence
    return state
