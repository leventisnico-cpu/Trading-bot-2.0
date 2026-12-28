"""Agents 8 and 10: the trade journal, and analytics computed from it.

The journal is two append-only events per trade (open, close). Rule-following
is measured by re-running the checks at fill time, never self-reported.
"""
from __future__ import annotations

import statistics
from datetime import datetime

from . import alerts, planner
from .common import NY, Desk, DeskError, commission, number, parse_ts, session_bucket

# "halt": closed by a safety limit (daily loss, drawdown or kill switch), not by choice.
# "data_end": a simulated trade still open when the price file ran out.
EXIT_REASONS = ("target", "stop", "time", "halt", "data_end", "discretionary")


def trades(desk: Desk) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for rec in desk.read("trades"):
        if rec["event"] == "open":
            out[rec["id"]] = dict(rec, closed=None)
        else:
            out[rec["id"]]["closed"] = rec
    return out


def account(desk: Desk, rules: dict, now: datetime) -> dict:
    """Everything the daily limits need, folded from the journal."""
    base = rules["account"]["equity"]
    book = trades(desk)
    closed = sorted((t for t in book.values() if t["closed"]), key=lambda t: parse_ts(t["closed"]["ts"]))
    today = now.astimezone(NY).date()
    equity = peak = base
    for t in closed:
        equity += t["closed"]["pnl"]
        peak = max(peak, equity)
    closed_today = [t for t in closed if parse_ts(t["closed"]["ts"]).date() == today]
    streak = 0
    for t in reversed(closed_today):
        if t["closed"]["pnl"] >= 0:
            break
        streak += 1
    open_ = [t for t in book.values() if not t["closed"]]
    pnl_today = sum(t["closed"]["pnl"] for t in closed_today)
    return {
        "equity": equity,
        "day_start_equity": equity - pnl_today,
        "drawdown_pct": 100 * (peak - equity) / peak if peak > 0 else 0.0,
        "pnl_today": pnl_today,
        "trades_today": sum(parse_ts(t["ts"]).date() == today for t in book.values()),
        "loss_streak_today": streak,
        "open": open_,
        "open_risk": sum(t["risk"] for t in open_),
    }


def open_trade(desk: Desk, *, now: datetime, price: float, shares: float, plan_id: str | None = None,
               symbol: str | None = None, direction: str | None = None, stop: float | None = None,
               emotion: str = "") -> dict:
    """Record a fill. A rule-breaking trade is still recorded, as broken:
    refusing to write it down would only hide it from the statistics."""
    rules = desk.rules()
    price, shares = number(price, "price"), number(shares, "shares")
    broken: list[str] = []
    target = exit_by = None
    if plan_id:
        plan = planner.load_plan(desk, plan_id)["plan"]
        if any(t.get("plan_id") == plan_id for t in trades(desk).values()):
            raise DeskError(f"plan {plan_id} already has a trade; write a new plan")
        symbol, direction = plan["symbol"], plan["direction"]
        stop, target, exit_by = plan["stop"], plan["target"], plan["exit_by"]
        # The rules apply to what was actually bought, not what was intended.
        actual = dict(plan, shares=shares, entry=dict(plan["entry"], price=price))
        result = planner.evaluate(actual, rules, account(desk, rules, now), planner.load_calendar(desk), now)
        broken = [c["check"] for c in result["checks"] if not c["ok"]]
    else:
        if not (symbol and direction in ("long", "short") and stop):
            raise DeskError("an unplanned trade still needs --symbol, --direction and --stop")
        broken = ["no plan"]
    stop = number(stop, "stop")
    risk = (price - stop) * shares * (1 if direction == "long" else -1)
    if risk <= 0 and plan_id:
        # A resting order can fill beyond its stop on a gap. That loss is real
        # and must be journalled, so measure it against the risk planned.
        risk = abs(plan["entry"]["price"] - stop) * shares
        broken.append("filled beyond the stop")
    if risk <= 0:
        raise DeskError("stop is on the wrong side of the fill price; the risk is undefined")
    rec = {
        "event": "open", "id": f"T{len(trades(desk)) + 1:04d}", "ts": now.isoformat(), "plan_id": plan_id,
        "symbol": symbol.upper(), "direction": direction, "price": price, "shares": shares, "stop": stop,
        "target": target, "exit_by": exit_by, "risk": round(risk, 4),
        "broken_rules": broken, "emotion": emotion,
    }
    desk.append("trades", rec)
    if plan_id:
        alerts.cancel(desk, now, plan_id=plan_id)
    alerts.for_trade(desk, rec, now)
    return rec


def close_trade(desk: Desk, trade_id: str, *, now: datetime, price: float, reason: str,
                fees: float | None = None, emotion: str = "", worked: str = "", repeat: str = "",
                ideas: str = "", chart: str = "") -> dict:
    rules = desk.rules()
    price = number(price, "price")
    if reason not in EXIT_REASONS:
        raise DeskError(f"exit reason must be one of {EXIT_REASONS}")
    t = trades(desk).get(trade_id)
    if t is None:
        raise DeskError(f"no trade {trade_id}")
    if t["closed"]:
        raise DeskError(f"{trade_id} is already closed")
    if now < parse_ts(t["ts"]):
        raise DeskError("the exit is earlier than the entry")
    if fees is None:
        fees = 2 * commission(rules, t["shares"])
    elif fees < 0:
        raise DeskError("fees cannot be negative")
    sign = 1 if t["direction"] == "long" else -1
    pnl = (price - t["price"]) * t["shares"] * sign - fees
    broken = []
    if reason == "discretionary":
        broken.append("exit was not in the plan")
    if t["exit_by"] and now > parse_ts(t["exit_by"]):
        broken.append("held past the time limit")
    rec = {
        "event": "close", "id": trade_id, "ts": now.isoformat(), "price": price, "reason": reason,
        "fees": round(fees, 4), "pnl": round(pnl, 4), "r": round(pnl / t["risk"], 4),
        "broken_rules": broken, "emotion": emotion, "worked": worked, "repeat": repeat,
        "ideas": ideas, "chart": chart,
    }
    desk.append("trades", rec)
    alerts.cancel(desk, now, trade_id=trade_id)
    t["closed"] = rec
    page = desk.path("journal", f"{trade_id}.md")
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(render_entry(t), encoding="utf-8")
    return rec


def render_entry(t: dict) -> str:
    c = t["closed"]
    broken = t["broken_rules"] + c["broken_rules"]
    blank = "_not recorded_"
    return "\n".join([
        f"# {t['id']} {t['symbol']} {t['direction']}: {c['r']:+.2f}R ({c['pnl']:+.2f})", "",
        "## Journal entry", "",
        f"- Plan: {t['plan_id'] or 'none'}",
        f"- In: {t['shares']:g} @ {t['price']:g}, {t['ts']}",
        f"- Out: {c['price']:g} ({c['reason']}), {c['ts']}",
        f"- Stop {t['stop']:g}, target {t['target'] or 'none'}, risk {t['risk']:.2f}, fees {c['fees']:.2f}",
        f"- Emotion tagged: {', '.join(x for x in (t['emotion'], c['emotion']) if x) or 'none'}", "",
        "## Chart screenshot", "", c["chart"] or blank, "",
        "## Rule check", "", "All rules followed." if not broken else "Broken: " + "; ".join(broken), "",
        "## What worked", "", c["worked"] or blank, "",
        "## What to repeat", "", c["repeat"] or blank, "",
        "## New ideas", "", c["ideas"] or blank,
        "", "_One trade is one data point. New ideas go to `replay` before they go into a plan._", "",
    ])


MIN_BUCKET = 20


def analytics(desk: Desk) -> dict:
    done = [t for t in trades(desk).values() if t["closed"]]
    out: dict = {"trades": len(done), "open": len(trades(desk)) - len(done)}
    if not done:
        return out
    rs = [t["closed"]["r"] for t in done]
    wins = sum(t["closed"]["pnl"] for t in done if t["closed"]["pnl"] > 0)
    losses = -sum(t["closed"]["pnl"] for t in done if t["closed"]["pnl"] < 0)
    clean = [t for t in done if not t["broken_rules"] and not t["closed"]["broken_rules"]]
    dirty = [t for t in done if t not in clean]

    def mean_r(ts):
        return round(statistics.mean(t["closed"]["r"] for t in ts), 3) if ts else None

    out.update({
        "net_pnl": round(sum(t["closed"]["pnl"] for t in done), 2),
        "win_rate_pct": round(100 * sum(r > 0 for r in rs) / len(rs), 1),
        "expectancy_r": round(statistics.mean(rs), 3),
        "profit_factor": round(wins / losses, 2) if losses else None,
        "rules_followed_pct": round(100 * len(clean) / len(done), 1),
        "expectancy_r_rules_followed": mean_r(clean),
        "expectancy_r_rules_broken": mean_r(dirty),
        "emotional_trades": sum(bool(t["emotion"] or t["closed"]["emotion"]) for t in done),
    })
    if len(rs) >= 2:
        half = 1.96 * statistics.stdev(rs) / len(rs) ** 0.5
        out["expectancy_r_95ci"] = [round(out["expectancy_r"] - half, 3), round(out["expectancy_r"] + half, 3)]
    buckets: dict[str, list] = {}
    for t in done:
        buckets.setdefault(session_bucket(parse_ts(t["ts"])), []).append(t)
    out["by_entry_time"] = {k: {"trades": len(v), "expectancy_r": mean_r(v)} for k, v in buckets.items()}
    ranked = [(mean_r(v), k) for k, v in buckets.items() if len(v) >= MIN_BUCKET]
    out["best_time"] = max(ranked)[1] if len(ranked) >= 2 else \
        f"not enough data (needs {MIN_BUCKET}+ trades in at least two time buckets)"
    lo = out.get("expectancy_r_95ci", [None])[0]
    if len(rs) < 100:
        out["reading"] = f"{len(rs)} closed trades: too few to tell skill from luck. Judge rule-following, not profit."
    elif lo is not None and lo > 0:
        out["reading"] = "Expectancy is above zero at 95% confidence on this journal."
    else:
        out["reading"] = "Expectancy cannot be told apart from zero."
    return out
