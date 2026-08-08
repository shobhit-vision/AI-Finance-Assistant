"""Central tool registry. Agents discover tools here rather than importing
concrete tool modules directly, so enable/disable and fallback logic stay
in one place.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolDefinition:
    name: str
    capability: str  # e.g. "market_prices", "filings", "news_search"
    fn: Callable[..., Any]
    cost: str = "low"  # low|medium|high
    freshness: str = "live"  # live|delayed|static
    reliability: str = "medium"  # low|medium|high
    requires_auth: bool = False
    enabled: bool = True
    disabled_reason: str = ""


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def disable(self, name: str, reason: str = "") -> None:
        if name in self._tools:
            self._tools[name].enabled = False
            self._tools[name].disabled_reason = reason

    def enable(self, name: str) -> None:
        if name in self._tools:
            self._tools[name].enabled = True
            self._tools[name].disabled_reason = ""

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def by_capability(self, capability: str) -> list[ToolDefinition]:
        """Return enabled tools for a capability, best reliability first."""
        rank = {"high": 0, "medium": 1, "low": 2}
        candidates = [
            t for t in self._tools.values() if t.capability == capability and t.enabled
        ]
        return sorted(candidates, key=lambda t: rank.get(t.reliability, 3))

    def status(self) -> dict[str, dict[str, Any]]:
        return {
            name: {
                "enabled": t.enabled,
                "capability": t.capability,
                "reliability": t.reliability,
                "disabled_reason": t.disabled_reason,
            }
            for name, t in self._tools.items()
        }


def build_default_registry() -> ToolRegistry:
    """Wire up all tool modules. Missing credentials disable a tool rather
    than crash the app (graceful degradation, section 38 of the spec)."""
    from app.config import settings
    from tools import sec_edgar, web_search, yahoo_finance

    registry = ToolRegistry()

    registry.register(
        ToolDefinition(
            name="yahoo_finance",
            capability="market_prices",
            fn=yahoo_finance.get_quote,
            cost="low",
            freshness="live",
            reliability="medium",
        )
    )
    registry.register(
        ToolDefinition(
            name="yahoo_finance_fundamentals",
            capability="fundamentals",
            fn=yahoo_finance.get_fundamentals,
            cost="low",
            freshness="delayed",
            reliability="medium",
        )
    )
    registry.register(
        ToolDefinition(
            name="sec_edgar",
            capability="filings",
            fn=sec_edgar.get_recent_filings,
            cost="low",
            freshness="live",
            reliability="high",
            requires_auth=True,
            enabled=bool(settings.sec_user_agent),
            disabled_reason="" if settings.sec_user_agent else "SEC_USER_AGENT not configured",
        )
    )
    registry.register(
        ToolDefinition(
            name="web_search",
            capability="news_search",
            fn=web_search.search,
            cost="medium",
            freshness="live",
            reliability="medium",
            requires_auth=True,
            enabled=settings.tavily_enabled,
            disabled_reason="" if settings.tavily_enabled else "TAVILY_API_KEY not configured",
        )
    )
    return registry


registry = build_default_registry()
