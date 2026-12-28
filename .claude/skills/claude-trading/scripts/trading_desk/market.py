"""Agents 5, 7 and 9: measure moves, rank pre-market gaps, age big-money filings.

These functions only measure. Causes and context need sourced research, which
is the job of the instructions in references/research.md.
"""
from __future__ import annotations

import statistics
from datetime import date, datetime

from .common import Bars, DeskError, number, parse_ts

VOL_WINDOW = 60


def _sigma(closes: list[float]) -> float | None:
    """Daily move size (std dev, %) over the trailing window."""
    if len(closes) < VOL_WINDOW + 1:
        return None
    tail = closes[-VOL_WINDOW - 1:]
    return statistics.stdev(100 * (b / a - 1) for a, b in zip(tail, tail[1:])) or None


def movers(bars: Bars, *, top: int = 5, last: int | None = None) -> list[dict]:
    """Largest close-to-close moves, scaled by the volatility known beforehand."""
    if bars.intraday:
        raise DeskError("movers needs daily bars")
    rows = bars.rows
    closes = [b.close for b in rows]
    out = []
    for i in range(max(1, len(rows) - last) if last else 1, len(rows)):
        move = 100 * (closes[i] / closes[i - 1] - 1)
        sigma = _sigma(closes[max(0, i - VOL_WINDOW - 1):i])
        out.append({"date": rows[i].ts.date().isoformat(), "move_pct": round(move, 2),
                    "times_normal": round(abs(move) / sigma, 1) if sigma else None})
    return sorted(out, key=lambda m: -abs(m["move_pct"]))[:top]


def scan(quotes: dict, watch: list[str], now: datetime, history: dict[str, Bars]) -> dict:
    """Rank the watchlist by gap from the prior close."""
    ranked, skipped = [], []
    for sym in watch:
        q = quotes.get(sym)
        try:
            if q is None:
                raise DeskError("no quote")
            asof = parse_ts(q.get("asof"))
            if asof.date() != now.date() or (asof - now).total_seconds() > 120:
                raise DeskError(f"quote is from {q['asof']}, not this morning")
            gap = 100 * (number(q.get("price"), "price") / number(q.get("prev_close"), "prev_close") - 1)
        except DeskError as exc:
            skipped.append({"symbol": sym, "why": str(exc)})
            continue
        past = [b.close for b in history[sym].rows if b.ts.date() < now.date()] if sym in history else []
        sigma = _sigma(past)
        size = abs(gap) / sigma if sigma else None
        ranked.append({"symbol": sym, "gap_pct": round(gap, 2),
                       "times_normal": round(size, 1) if size is not None else None,
                       "note": "no history given" if size is None else
                       "unusual" if size >= 1 else "ordinary noise"})
    ranked.sort(key=lambda r: -abs(r["gap_pct"]))
    return {"ranked": ranked, "skipped": skipped}


# What each source can and cannot say. A print always has a buyer AND a seller.
SOURCES = {
    "13F": "quarter-end long holdings; shorts and most hedges are not shown",
    "form4": "company insiders",
    "congress": "disclosed in dollar ranges, not exact amounts",
    "options": "direction unknown: every contract has a buyer and a seller, and many are hedges",
    "darkpool": "direction unknown: prints do not say who started the trade",
}


def big_money(records: list[dict], watch: list[str], today: date) -> list[dict]:
    out = []
    for i, r in enumerate(records):
        for key in ("source", "who", "symbol", "action", "trade_date", "disclosed_date", "url"):
            if not r.get(key):
                raise DeskError(f"big-money record {i} is missing {key}")
        if r["source"] not in SOURCES:
            raise DeskError(f"big-money record {i}: source must be one of {', '.join(SOURCES)}")
        try:
            traded, shown = date.fromisoformat(r["trade_date"]), date.fromisoformat(r["disclosed_date"])
        except ValueError as exc:
            raise DeskError(f"big-money record {i}: dates must be YYYY-MM-DD") from exc
        if not traded <= shown <= today:
            raise DeskError(f"big-money record {i}: dates are out of order or in the future")
        if r["symbol"].upper() not in watch:
            continue
        age = (today - traded).days
        out.append({"symbol": r["symbol"].upper(), "who": r["who"], "source": r["source"],
                    "action": "unknown direction" if r["source"] in ("options", "darkpool") else r["action"],
                    "days_since_trade": age, "days_to_disclosure": (shown - traded).days,
                    "use": "stale: background only" if age > 10 else "context only",
                    "limits": SOURCES[r["source"]], "url": r["url"]})
    return sorted(out, key=lambda r: r["days_since_trade"])
