"""News agent: uses web search only when the router determined it's needed.
Treats all returned snippets as untrusted external content.
"""
from __future__ import annotations

from agents.safety import sanitize_external_content
from graph.state import AgentState, EvidenceItem
from tools.registry import registry


def run_news_agent(state: AgentState) -> AgentState:
    entities = state.get("routing", {}).get("entities", [])
    message = state.get("current_message", "")
    tools = registry.by_capability("news_search")
    financial_data = dict(state.get("financial_data", {}))
    evidence: list[EvidenceItem] = list(state.get("research_evidence", []))

    if not tools:
        state.setdefault("errors", []).append(
            "web search unavailable (TAVILY_API_KEY not configured)"
        )
        state["financial_data"] = financial_data
        return state

    tool = tools[0]
    query = " ".join(entities) + " " + message if entities else message
    result = tool.fn(query.strip())

    sanitized_results = [
        {**r, "snippet": sanitize_external_content(r.get("snippet", ""), r.get("url", "web"))}
        for r in result.get("results", [])
    ]
    result = {**result, "results": sanitized_results}

    financial_data["news"] = result
    evidence.append(
        EvidenceItem(
            claim="recent news context",
            source="web_search",
            source_type="news",
            verified=result.get("verified", False),
            retrieved_at=result.get("retrieved_at", ""),
        )
    )

    state["financial_data"] = financial_data
    state["research_evidence"] = evidence
    return state
