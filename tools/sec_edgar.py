"""SEC EDGAR tool. SEC requires a descriptive User-Agent header identifying
the requester — this is read from settings and the tool refuses to call
EDGAR without one, rather than risk being blocked or misattributed.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

import httpx

from app.config import settings

_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
_TICKER_MAP_URL = "https://www.sec.gov/files/company_tickers.json"

_ticker_to_cik_cache: dict[str, int] | None = None


def _load_ticker_map() -> dict[str, int]:
    global _ticker_to_cik_cache
    if _ticker_to_cik_cache is not None:
        return _ticker_to_cik_cache
    headers = {"User-Agent": settings.sec_user_agent}
    resp = httpx.get(_TICKER_MAP_URL, headers=headers, timeout=settings.tool_timeout_seconds)
    resp.raise_for_status()
    data = resp.json()
    _ticker_to_cik_cache = {row["ticker"].upper(): row["cik_str"] for row in data.values()}
    return _ticker_to_cik_cache


def get_recent_filings(ticker: str, limit: int = 5) -> dict[str, Any]:
    """Return the most recent SEC filings for a ticker. Never invents a
    filing — if the ticker can't be resolved or EDGAR is unreachable, it
    reports that explicitly (verified=False)."""
    if not settings.sec_user_agent:
        return _unverified(ticker, "SEC_USER_AGENT not configured")

    try:
        cik_map = _load_ticker_map()
        cik = cik_map.get(ticker.upper())
        if cik is None:
            return _unverified(ticker, "ticker not found in SEC company list")

        headers = {"User-Agent": settings.sec_user_agent}
        resp = httpx.get(
            _SUBMISSIONS_URL.format(cik=cik), headers=headers, timeout=settings.tool_timeout_seconds
        )
        resp.raise_for_status()
        data = resp.json()
        recent = data.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])[:limit]
        dates = recent.get("filingDate", [])[:limit]
        accession = recent.get("accessionNumber", [])[:limit]

        filings = [
            {"form": f, "filed_at": d, "accession_number": a}
            for f, d, a in zip(forms, dates, accession)
        ]

        return {
            "ticker": ticker.upper(),
            "verified": True,
            "filings": filings,
            "source": "sec_edgar",
            "retrieved_at": dt.datetime.utcnow().isoformat(),
        }
    except Exception as exc:  # noqa: BLE001
        return _unverified(ticker, str(exc))


def _unverified(ticker: str, reason: str) -> dict[str, Any]:
    return {
        "ticker": ticker.upper(),
        "verified": False,
        "reason": reason,
        "filings": [],
        "source": "sec_edgar",
        "retrieved_at": dt.datetime.utcnow().isoformat(),
    }
