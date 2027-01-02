"""Agent 3: replay a setup on past bars and decide whether the result is evidence.

Pessimistic by design: signals act on the NEXT bar's open, costs on both
sides, gaps fill at the open, and a bar touching both stop and target is a loss.
"""
from __future__ import annotations

import hashlib
import json
import statistics
from datetime import datetime
from statistics import NormalDist

from .common import (Bar, Bars, Desk, DeskError, commission, is_coin, parse_ts, rules_for, session_bucket,
                     slip_fraction)

SETUPS = {
    "breakout": "close above (short: below) the extreme close of the previous `lookback` bars",
    "pullback": "close on the trend side of its `lookback`-bar average after `down_bars` closes against it",
    "every_bar": "no signal at all; a control, not a strategy",
}


def normalise(setup: dict) -> dict:
    name = setup.get("name")
    if name not in SETUPS:
        raise DeskError(f"setup {name!r} cannot be replayed; mechanical setups: {', '.join(SETUPS)}")
    out = {"name": name}
    if name != "every_bar":
        out["lookback"] = int(setup.get("lookback", 20 if name == "breakout" else 200))
    if name == "pullback":
        out["down_bars"] = int(setup.get("down_bars", 3))
    if any(isinstance(v, int) and v < 1 for v in out.values()):
        raise DeskError("setup parameters must be at least 1")
    return out


def signals(rows: list[Bar], setup: dict, sign: int) -> list[int]:
    """Indexes of bars whose CLOSE completes the setup, using no later bar."""
    c = [b.close for b in rows]
    if setup["name"] == "every_bar":
        return list(range(len(c)))
    n, out = setup["lookback"], []
    if setup["name"] == "breakout":
        for i in range(n, len(c)):
            prior = c[i - n:i]
            if (c[i] > max(prior)) if sign > 0 else (c[i] < min(prior)):
                out.append(i)
        return out
    k, total = setup["down_bars"], 0.0
    for i, x in enumerate(c):
        total += x - (c[i - n] if i >= n else 0.0)
        if i < max(n - 1, k):
            continue
        if (x - total / n) * sign > 0 and all((c[j] - c[j - 1]) * sign < 0 for j in range(i - k + 1, i + 1)):
            out.append(i)
    return out


def simulate(rows: list[Bar], i: int, sign: int, stop_pct: float, target_pct: float, max_bars: int,
             slip: float, comm: float) -> dict | None:
    """One trade signalled at bar i. None if the data ends before it resolves."""
    if i + 1 >= len(rows):
        return None
    raw = rows[i + 1].open
    entry = raw * (1 + sign * slip)
    stop, target = entry * (1 - sign * stop_pct), entry * (1 + sign * target_pct)
    for j in range(i + 1, i + 1 + max_bars):
        if j >= len(rows):
            return None
        b = rows[j]
        worst, best = (b.low, b.high) if sign > 0 else (b.high, b.low)
        if j > i + 1 and (b.open - stop) * sign <= 0:
            px, why = b.open, "stop (gap)"
        elif (worst - stop) * sign <= 0:
            px, why = stop, "stop"
        elif (best - target) * sign >= 0:
            px, why = target, "target"
        elif j == i + max_bars:
            px, why = b.close, "time"
        else:
            continue
        if why != "target":           # a resting limit order does not slip
            px *= 1 - sign * slip
        r = ((px - entry) * sign / entry - comm) / stop_pct
        return {"entry_ts": rows[i + 1].ts, "exit_ts": b.ts, "exit_index": j, "why": why, "r": r}
    return None


def run(bars: Bars, *, symbol: str, direction: str, setup: dict, stop_pct: float, target_pct: float,
        max_bars: int, rules: dict, trials: int) -> dict:
    if direction not in ("long", "short"):
        raise DeskError("direction must be long or short")
    if not (0 < stop_pct < 1 and 0 < target_pct and max_bars >= 1):
        raise DeskError("stop, target and max bars must be positive (stop below 100%)")
    setup, sign, ev = normalise(setup), 1 if direction == "long" else -1, rules["evidence"]
    rules = rules_for(rules, symbol)
    slip, equity = slip_fraction(rules), rules["account"]["equity"]
    comm = 0.0
    if equity > 0:
        r = rules["risk"]
        notional = equity * min(r["risk_per_trade_pct"] / 100 / stop_pct, r["max_position_pct"] / 100)
        comm = 2 * commission(rules, notional / bars.rows[-1].close, bars.rows[-1].close) / notional
    args = (sign, stop_pct, target_pct, max_bars, slip, comm)

    taken, free_from = [], 0
    signalled = signals(bars.rows, setup, sign)
    for i in signalled:
        if i < free_from:
            continue                  # one position at a time
        t = simulate(bars.rows, i, *args)
        if t:
            taken.append(t)
            free_from = t["exit_index"]
    # Same exits, entered on every bar: what the market gave away for free.
    base = [t["r"] for i in range(len(bars.rows)) if (t := simulate(bars.rows, i, *args))]
    baseline = statistics.mean(base) if base else 0.0

    rs, reasons = [t["r"] for t in taken], []
    out = {"symbol": symbol, "direction": direction, "setup": setup, "stop_pct": round(100 * stop_pct, 2),
           "target_pct": round(100 * target_pct, 2), "max_bars": max_bars, "from": bars.rows[0].ts.isoformat(),
           "to": bars.rows[-1].ts.isoformat(), "bars": len(bars.rows), "trades": len(rs), "trials": trials,
           "baseline_r": round(baseline, 4),
           "last_signal": bars.rows[signalled[-1]].ts.isoformat() if signalled else None,
           "signal_on_latest_bar": bool(signalled) and signalled[-1] == len(bars.rows) - 1}
    if len(rs) < ev["min_trades"]:
        reasons.append(f"only {len(rs)} trades; {ev['min_trades']:g} needed")
    if len(rs) >= 2:
        mean, se = statistics.mean(rs), statistics.stdev(rs) / len(rs) ** 0.5
        low = mean - NormalDist().inv_cdf(1 - ev["alpha"] / max(trials, 1)) * se
        start, end = bars.rows[0].ts, bars.rows[-1].ts
        cut = end - (end - start) * ev["recent_fraction"]
        recent = [t["r"] for t in taken if t["entry_ts"] >= cut]
        out.update({"expectancy_r": round(mean, 4), "lower_bound_r": round(low, 4),
                    "win_rate_pct": round(100 * sum(r > 0 for r in rs) / len(rs), 1),
                    "worst_r": round(min(rs), 2), "recent_trades": len(recent),
                    "recent_expectancy_r": round(statistics.mean(recent), 4) if recent else None,
                    "exits": {w: sum(t["why"] == w for t in taken) for w in sorted({t["why"] for t in taken})}})
        if low <= 0:
            reasons.append("expectancy is not distinguishable from zero after correcting for variants tried")
        if low <= baseline:
            reasons.append("does not beat entering on every bar with the same exits")
        if not recent or statistics.mean(recent) <= 0:
            reasons.append("the most recent period does not make money")
        if bars.intraday:
            spans: dict[str, list] = {}
            for t in taken:
                spans.setdefault(session_bucket(t["entry_ts"]), []).append(t["r"])
            out["by_entry_time"] = {k: {"trades": len(v), "expectancy_r": round(statistics.mean(v), 4)}
                                    for k, v in spans.items()}
    if setup["name"] == "every_bar":
        reasons.append("this is the control, not a setup")
    if bars.close_only:
        reasons.append("close-only prices cannot show whether a stop was hit inside a bar")
    if not equity:
        out["note"] = "commissions excluded: set [account] equity"
    out["verdict"] = "PASSED" if not reasons else "NOT PROVEN"
    out["reasons"] = reasons
    out["last_trades"] = [{"in": t["entry_ts"].isoformat(), "out": t["exit_ts"].isoformat(), "exit": t["why"],
                           "r": round(t["r"], 2)} for t in taken[-5:]]
    return out


# ---------------------------------------------------------------- trial ledger
def variant_key(symbol: str, direction: str, setup: dict, stop_pct: float, target_pct: float, max_bars: int) -> str:
    body = json.dumps([symbol, direction, normalise(setup), round(100 * stop_pct, 1),
                       round(100 * target_pct, 1), max_bars], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:12]


def run_logged(desk: Desk, bars: Bars, now: datetime, **kw) -> dict:
    """Run and record. Every distinct variant ever tried raises the bar for
    all of them; that is what makes shopping for a good backtest pointless."""
    key = variant_key(*(kw[k] for k in ("symbol", "direction", "setup", "stop_pct", "target_pct", "max_bars")))
    seen = {r["key"] for r in desk.read("replays")}
    result = run(bars, rules=desk.rules(), trials=len(seen | {key}), **kw)
    desk.append("replays", {"key": key, "ts": now.isoformat(),
                            **{k: v for k, v in result.items() if k != "last_trades"}})
    return dict(result, key=key)


def plan_params(plan: dict, now: datetime) -> dict:
    """Turn a plan's price levels into the relative rule that can be replayed."""
    entry = plan["entry"]["price"]
    start, end = now.date(), parse_ts(plan["exit_by"]).date()
    # Sessions after today, holidays not removed: entry is the bar after the signal. Coins trade every day.
    days = sum(1 for d in range(start.toordinal() + 1, end.toordinal() + 1)
               if datetime.fromordinal(d).weekday() < 5 or is_coin(plan["symbol"]))
    return {"symbol": plan["symbol"], "direction": plan["direction"], "setup": plan["setup"],
            "stop_pct": abs(entry - plan["stop"]) / entry, "target_pct": abs(plan["target"] - entry) / entry,
            "max_bars": max(days, 1)}


def evidence_for(desk: Desk, plan: dict, now: datetime) -> str:
    """Latest replay of this setup with similar exits, or UNTESTED."""
    try:
        want = plan_params(plan, now)
        setup = normalise(want["setup"])
    except (DeskError, KeyError, TypeError, ZeroDivisionError, AttributeError):
        return "UNTESTED: this setup is not mechanical, so it cannot be replayed"

    def near(a, b):
        return abs(a - b) <= 0.2 * b

    for r in reversed(desk.read("replays")):
        if (r["symbol"], r["direction"], r["setup"]) == (want["symbol"], want["direction"], setup) \
                and near(r["stop_pct"], 100 * want["stop_pct"]) and near(r["target_pct"], 100 * want["target_pct"]) \
                and abs(r["max_bars"] - want["max_bars"]) <= max(2, 0.2 * want["max_bars"]):
            return f"{r['verdict']} (tested buying the open after a signal close, not an intraday touch): " \
                f"{r['trades']} trades, {r.get('expectancy_r', 0):+.3f}R each" + \
                ("; " + "; ".join(r["reasons"]) if r["reasons"] else "")
    return "UNTESTED: run `replay` before trusting it"
