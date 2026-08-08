"""Builds a rich stock report: text summary + an optional chart image.
Used both by scheduled jobs and by on-demand "give me a report" requests.
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import matplotlib

matplotlib.use("Agg")  # headless rendering — no display needed
import matplotlib.pyplot as plt

from tools.yahoo_finance import get_price_history, get_quote


@dataclass
class ReportResult:
    text: str
    chart_png: bytes | None  # None if chart couldn't be generated


def build_stock_report(tickers: list[str], include_chart: bool = True) -> ReportResult:
    lines: list[str] = ["📊 *Scheduled Stock Report*\n"]
    chart_png: bytes | None = None
    chartable: list[tuple[str, list[dict]]] = []

    for ticker in tickers:
        quote = get_quote(ticker)
        if not quote.get("verified"):
            lines.append(f"⚠️ {ticker.upper()}: couldn't verify current price ({quote.get('reason', 'unknown')})")
            continue

        arrow = "📈" if (quote.get("change_pct") or 0) >= 0 else "📉"
        lines.append(
            f"{arrow} *{quote['ticker']}*: {quote['price']} {quote['currency']} "
            f"({quote['change_pct']:+.2f}% vs prev close)"
        )

        if include_chart:
            history = get_price_history(ticker, period="1mo")
            if history:
                chartable.append((ticker.upper(), history))

    if include_chart and chartable:
        chart_png = _render_chart(chartable)
    elif include_chart and not chartable:
        lines.append("\n⚠️ Chart unavailable — no price history could be verified.")

    lines.append("\nSource: Yahoo Finance · not investment advice.")
    return ReportResult(text="\n".join(lines), chart_png=chart_png)


def _render_chart(series: list[tuple[str, list[dict]]]) -> bytes:
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    for ticker, history in series:
        dates = [row["date"] for row in history]
        closes = [row["close"] for row in history]
        ax.plot(dates, closes, label=ticker, linewidth=2)

    ax.set_title("1-Month Price Trend")
    ax.set_ylabel("Close Price")
    ax.legend(loc="upper left")
    ax.tick_params(axis="x", rotation=45)
    # Thin out x labels so it stays readable
    step = max(len(series[0][1]) // 8, 1)
    ax.set_xticks(range(0, len(series[0][1]), step))
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()
