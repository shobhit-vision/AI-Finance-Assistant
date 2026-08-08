"""Typed graph state. Kept minimal and serializable — large documents and
tool payloads are referenced by ID where possible, not duplicated in full
(section 7 of the spec). This is ephemeral per-turn execution state, not
long-term memory (that lives in database/models.py Memory).
"""
from __future__ import annotations

from typing import Any, TypedDict


class RoutingDecision(TypedDict, total=False):
    intent: str
    entities: list[str]
    requires_web: bool
    requires_financial_data: bool
    requires_filings: bool
    requires_document_analysis: bool
    required_agents: list[str]
    execution_order: list[str]
    clarification_required: bool
    clarification_question: str | None


class EvidenceItem(TypedDict, total=False):
    claim: str
    source: str
    source_type: str  # market_data | filing | news | fundamentals
    verified: bool
    retrieved_at: str


class AgentState(TypedDict, total=False):
    # Identity
    user_id: int
    telegram_chat_id: str
    conversation_id: int

    # Input
    current_message: str
    input_type: str  # text | voice | image | document

    # Context
    conversation_context: list[dict[str, str]]
    relevant_memory: list[str]
    user_profile: dict[str, Any]

    # Routing
    routing: RoutingDecision

    # Execution
    selected_agents: list[str]
    tool_results: dict[str, Any]
    research_evidence: list[EvidenceItem]
    financial_data: dict[str, Any]
    document_context: str | None

    # Safety
    risk_flags: list[str]
    blocked: bool
    block_reason: str | None

    # Output
    confidence: str  # high | medium | low
    intermediate_findings: list[str]
    final_answer: str
    response_policy: dict[str, Any]

    # Memory
    memory_candidates: list[dict[str, Any]]

    # Bookkeeping
    execution_metadata: dict[str, Any]
    errors: list[str]
    step_count: int
