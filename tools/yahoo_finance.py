"""Yahoo Finance tool. Wraps yfinance and always returns evidence metadata
(source, retrieved_at) so the synthesis agent can distinguish verified data
from guesses. Never fabricates a value when yfinance returns nothing.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

import yfinance as yf


def get_quote(ticker: str) -> dict[str, Any]:
    """Fetch current/last price and daily change for a ticker."""
    try:
        t = yf.Ticker(ticker)
        info = t.fast_info
        price = getattr(info, "last_price", None)
        prev_close = getattr(info, "previous_close", None)
        if price is None:
            return _unverified(ticker, "no price data returned")

        change_pct = None
        if prev_close:
            change_pct = round((price - prev_close) / prev_close * 100, 2)

        return {
            "ticker": ticker.upper(),
            "verified": True,
            "price": round(float(price), 2),
            "previous_close": round(float(prev_close), 2) if prev_close else None,
            "change_pct": change_pct,
            "currency": getattr(info, "currency", "USD"),
            "source": "yahoo_finance",
            "retrieved_at": dt.datetime.utcnow().isoformat(),
        }
    except Exception as exc:  # noqa: BLE001 — tool must fail safe, not crash the graph
        return _unverified(ticker, str(exc))


def get_fundamentals(ticker: str) -> dict[str, Any]:
    """Fetch a small, high-signal set of fundamentals for a ticker."""
    try:
        t = yf.Ticker(ticker)
        info = t.info or {}
        if not info:
            return _unverified(ticker, "no fundamentals data returned")

        return {
            "ticker": ticker.upper(),
            "verified": True,
            "market_cap": info.get("marketCap"),
            "pe_ratio": info.get("trailingPE"),
            "eps": info.get("trailingEps"),
            "revenue_growth": info.get("revenueGrowth"),
            "profit_margin": info.get("profitMargins"),
            "sector": info.get("sector"),
            "source": "yahoo_finance",
            "retrieved_at": dt.datetime.utcnow().isoformat(),
        }
    except Exception as exc:  # noqa: BLE001
        return _unverified(ticker, str(exc))


def get_price_history(ticker: str, period: str = "1mo") -> list[dict[str, Any]] | None:
    """Return OHLC history for charting. None if unavailable — caller must
    handle absence rather than fake a chart."""
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period=period)
        if hist.empty:
            return None
        return [
            {"date": idx.strftime("%Y-%m-%d"), "close": round(float(row["Close"]), 2)}
            for idx, row in hist.iterrows()
        ]
    except Exception:  # noqa: BLE001
        return None


def _unverified(ticker: str, reason: str) -> dict[str, Any]:
    return {
        "ticker": ticker.upper(),
        "verified": False,
        "reason": reason,
        "source": "yahoo_finance",
        "retrieved_at": dt.datetime.utcnow().isoformat(),
    }
