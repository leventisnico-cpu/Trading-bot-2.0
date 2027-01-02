"""Setups and trade outcomes. Entry and stop rules S1/S2 are the skill's own functions."""

import datetime
from dataclasses import dataclass

from .skill import entry as E, exit_ as X

SLIP = 0.00025        # spread and slippage, per side, as a share of price
COMMISSION = 0.0035   # dollars per share, per side
LAST = 77             # the 15:55 bar: everything is out at its open
WARMUP = 14
TOP = 20


@dataclass
class Trade:
    day: str
    symbol: str
    side: int          # +1 long, -1 short
    slot_in: int       # filled at the close (S1, S2) or inside (S3) this bar
    entry: float       # before costs
    stop: float
    target: float | None
    rvol: float
    slot_out: int = -1
    exit: float = 0.0
    why: str = ""

    @property
    def risk(self):
        return abs(self.entry - self.stop)

    @property
    def cost(self):
        """Dollars per share, both sides."""
        return SLIP * (self.entry + self.exit) + 2 * COMMISSION

    @property
    def gross_r(self):
        return self.side * (self.exit - self.entry) / self.risk

    @property
    def net_r(self):
        return self.gross_r - self.cost / self.risk


def stats(days, day, n_bars):
    """(relative volume of the first n bars, 14-day average daily range), from earlier sessions."""
    prior = [d for d in sorted(days) if d < day][-WARMUP:]
    if len(prior) < WARMUP or any(k not in days[day] for k in range(n_bars)):
        return None
    vols = [sum(days[d][k]["v"] for k in range(n_bars) if k in days[d]) for d in prior]
    ranges, close = [], None
    for d in prior:
        bars = days[d].values()
        hi, lo = max(b["h"] for b in bars), min(b["l"] for b in bars)
        ranges.append(max(hi, close or hi) - min(lo, close or lo))
        close = days[d][max(days[d])]["c"]
    avg = sum(vols) / WARMUP
    if not avg:
        return None
    return sum(days[day][k]["v"] for k in range(n_bars)) / avg, sum(ranges) / WARMUP


def in_play(book, day, n_bars):
    """[(symbol, relative volume, average range)], busiest first."""
    rows = []
    for sym, days in book.items():
        s = stats(days, day, n_bars) if day in days else None
        if s and s[0] > 1 and s[1] > 0.5 and days[day][0]["o"] > 5:
            rows.append((sym, *s))
    return sorted(rows, key=lambda r: -r[1])[:TOP]


def skill_orb(sym, day, bars, rvol=0.0):
    """The skill's entry timer and exit planner on one session."""
    now = E.eastern_to_utc(datetime.datetime.fromisoformat(day + "T15:55:00"))
    chart = {"symbol": sym, "bars": [bars[k] for k in sorted(bars)]}
    res = E.evaluate(chart, now)
    if res["status"] != "triggered" or res["opening_range"]["bars"] < 3:
        return None
    rng, trig = res["opening_range"], res["trigger"]
    try:
        plan = X.compute(trig["price"], "or_mid", None, "r", X.D(1), rng["high"], rng["low"])
    except X.PlanError:
        return None
    return Trade(day, sym, 1, trig["bar_index"], float(plan["entry"]), float(plan["stop"]),
                 float(plan["target"]), rvol)


def published_orb(sym, day, bars, rvol, atr):
    first = bars[0]
    side = (first["c"] > first["o"]) - (first["c"] < first["o"])
    if not side:
        return None
    level = first["h"] if side > 0 else first["l"]
    for k in range(1, LAST):
        b = bars.get(k)
        if b and (b["h"] >= level if side > 0 else b["l"] <= level):
            px = max(level, b["o"]) if side > 0 else min(level, b["o"])
            return Trade(day, sym, side, k, px, px - side * 0.10 * atr, None, rvol)
    return None


def settle(t, bars, entry_bar=False):
    """Fill in the exit. entry_bar: the fill was inside the bar, so its range can hit the stop."""
    s = t.side
    for k in range(t.slot_in if entry_bar else t.slot_in + 1, LAST):
        b = bars.get(k)
        if not b:
            continue
        worst, best = (b["l"], b["h"]) if s > 0 else (b["h"], b["l"])
        if s * (worst - t.stop) <= 0:
            gap = k > t.slot_in and s * (b["o"] - t.stop) < 0
            t.slot_out, t.exit, t.why = k, b["o"] if gap else t.stop, "stop"
            return t
        if t.target is not None and s * (best - t.target) >= 0:
            t.slot_out, t.exit, t.why = k, t.target, "target"
            return t
    later = [k for k in bars if k > t.slot_in]
    if not later:
        t.slot_out, t.exit, t.why = t.slot_in, t.entry, "no data"
    elif LAST in bars:
        t.slot_out, t.exit, t.why = LAST, bars[LAST]["o"], "time"
    else:
        k = max(later)
        t.slot_out, t.exit, t.why = k, bars[k]["c"], "time"
    return t


def day_trades(book, day, test):
    out = []
    if test == "S1":
        picks = [(s, 0.0, 0.0) for s in book if day in book[s]]
    else:
        picks = in_play(book, day, 3 if test == "S2" else 1)
    for sym, rvol, atr in picks:
        bars = book[sym][day]
        t = published_orb(sym, day, bars, rvol, atr) if test == "S3" else skill_orb(sym, day, bars, rvol)
        if t:
            out.append(settle(t, bars, entry_bar=test == "S3"))
    return out
