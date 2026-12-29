"""Agents 1 and 4: the 12 plan checks, and the market calendar behind check 9."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timedelta

from .common import (Desk, DeskError, load_json, number, parse_ts, round_trip_cost, rules_for,
                     slip_fraction)

IMPACTS = ("HIGH", "MEDIUM", "LOW")
TRIGGERS = ("at_or_above", "at_or_below")


# ---------------------------------------------------------------- calendar
def validate_calendar(cal: dict) -> dict:
    """A calendar states the span it was verified for. Outside that span the
    desk knows nothing, and 'no events listed' must not read as 'quiet'."""
    if not isinstance(cal, dict) or not isinstance(cal.get("events"), list):
        raise DeskError("calendar needs verified_from, verified_through and an events list")
    lo, hi = parse_ts(cal.get("verified_from")), parse_ts(cal.get("verified_through"))
    if hi <= lo:
        raise DeskError("calendar verified_through must be after verified_from")
    for i, e in enumerate(cal["events"]):
        for key in ("name", "timestamp", "impact", "source"):
            if not e.get(key):
                raise DeskError(f"calendar event {i} is missing {key}")
        if e["impact"] not in IMPACTS:
            raise DeskError(f"calendar event {i}: impact must be one of {IMPACTS}")
        parse_ts(e["timestamp"])
    cal["events"].sort(key=lambda e: parse_ts(e["timestamp"]))
    return cal


def save_calendar(desk: Desk, source: str) -> dict:
    cal = validate_calendar(load_json(source))
    desk.home.mkdir(parents=True, exist_ok=True)
    desk.path("calendar.json").write_text(json.dumps(cal, indent=2) + "\n", encoding="utf-8")
    return cal


def load_calendar(desk: Desk) -> dict | None:
    path = desk.path("calendar.json")
    return validate_calendar(load_json(path)) if path.exists() else None


def events_between(cal: dict, start: datetime, end: datetime) -> list[dict]:
    return [e for e in cal["events"] if start <= parse_ts(e["timestamp"]) <= end]


def covers(cal: dict | None, start: datetime, end: datetime) -> bool:
    return bool(cal) and parse_ts(cal["verified_from"]) <= start and end <= parse_ts(cal["verified_through"])


# ---------------------------------------------------------------- sizing
def max_shares(rules: dict, equity: float, entry: float, stop: float, open_risk: float = 0.0) -> float:
    """Largest size whose loss at the stop, costs included, fits every cap."""
    r, step = rules["risk"], rules["account"]["share_step"]
    budget = equity * min(r["risk_per_trade_pct"], r["max_open_risk_pct"]) / 100
    budget = min(budget, equity * r["max_open_risk_pct"] / 100 - open_risk)
    if equity <= 0 or budget <= 0:
        return 0.0
    per_share = abs(entry - stop) + 2 * (slip_fraction(rules) + rules["costs"].get("commission_bps", 0.0) / 1e4) * entry
    shares = min(budget / per_share, equity * r["max_position_pct"] / 100 / entry)
    shares = math.floor(shares / step + 1e-9) * step
    # Commission has a floor per order, so step down until the total fits.
    while shares > 0 and shares * abs(entry - stop) + round_trip_cost(rules, shares, entry) > budget + 1e-9:
        shares -= step
    return round(max(shares, 0.0), 8)


# ---------------------------------------------------------------- the 12 checks
def evaluate(plan: dict, rules: dict, acct: dict, cal: dict | None, now: datetime) -> dict:
    """Run all 12 checks. Each one passes or fails; there is no 'warning'."""
    plan = dict(plan)
    rules = rules_for(rules, plan.get("symbol"))
    risk = rules["risk"]
    results: dict[str, tuple[bool, str]] = {}

    def check(name):
        def run(fn):
            try:
                results[name] = fn()
            except DeskError as exc:
                results[name] = (False, str(exc))
            except (KeyError, TypeError, AttributeError) as exc:
                results[name] = (False, f"missing or malformed field ({exc})")
        return run

    def levels():
        return (number(plan["entry"]["price"], "entry.price"), number(plan["stop"], "stop"),
                number(plan["target"], "target"))

    def sign():
        if plan["direction"] not in ("long", "short"):
            raise DeskError("needs a valid direction first")
        return 1 if plan["direction"] == "long" else -1

    if plan.get("shares") is None:
        try:
            entry, stop, _ = levels()
            plan["shares"] = max_shares(rules, acct["equity"], entry, stop, acct["open_risk"])
        except (DeskError, KeyError, TypeError):
            pass

    @check("1 Which market")
    def _():
        sym = str(plan["symbol"]).upper()
        return sym in rules["universe"]["symbols"], f"{sym}; allowed: {', '.join(rules['universe']['symbols'])}"

    @check("2 Up or down")
    def _():
        d = plan["direction"]
        if d not in ("long", "short"):
            return False, "direction must be long or short"
        if d == "short" and not rules["universe"]["allow_short"]:
            return False, "your rules forbid shorts; a down view means stand aside"
        return True, d

    @check("3 Entry price")
    def _():
        entry = levels()[0]
        trig, by = plan["entry"]["trigger"], parse_ts(plan["enter_by"])
        if trig not in TRIGGERS:
            return False, f"entry.trigger must be one of {TRIGGERS}"
        if by < now:
            return False, f"entry window closed at {by:%Y-%m-%d %H:%M} ET"
        return True, f"{trig.replace('_', ' ')} {entry:g} until {by:%Y-%m-%d %H:%M} ET"

    @check("4 Exit price")
    def _():
        entry, stop, _t = levels()
        return (entry - stop) * sign() > 0, f"stop {stop:g}, {100 * abs(entry - stop) / entry:.2f}% from entry"

    @check("5 Profit target")
    def _():
        entry, stop, target = levels()
        shares = number(plan["shares"], "trade size")
        cost = round_trip_cost(rules, shares, entry)
        gain = (target - entry) * sign() * shares - cost
        loss = abs(entry - stop) * shares + cost
        return gain / loss >= risk["min_reward_risk"], \
            f"target {target:g}, reward/risk {gain / loss:.2f} after costs (minimum {risk['min_reward_risk']:g})"

    @check("6 Trade size")
    def _():
        if acct["equity"] <= 0:
            return False, "set [account] equity in rules.toml first"
        entry, stop, _t = levels()
        cap = max_shares(rules, acct["equity"], entry, stop, acct["open_risk"])
        if cap <= 0:
            return False, "no size fits: the risk budget is smaller than one share step at this stop"
        shares = number(plan["shares"], "shares")
        loss = abs(entry - stop) * shares + round_trip_cost(rules, shares, entry)
        return shares <= cap + 1e-9, f"{shares:g} shares, loses {loss:.2f} at the stop; most allowed is {cap:g}"

    @check("7 Time limit")
    def _():
        by, out = parse_ts(plan["enter_by"]), parse_ts(plan["exit_by"])
        limit = timedelta(days=risk["max_holding_days"])
        return by < out <= now + limit, f"out by {out:%Y-%m-%d %H:%M} ET, within {risk['max_holding_days']:g} days"

    @check("8 Why this trade")
    def _():
        why, wrong = plan["thesis"].strip(), plan["invalidation"].strip()
        if len(why) < 40 or len(wrong) < 15:
            return False, "write a real thesis, and what would prove it wrong"
        if not plan["setup"]["name"]:
            return False, "name the setup so it can be replayed"
        return True, f"setup {plan['setup']['name']}; wrong if: {wrong}"

    @check("9 News check")
    def _():
        out = parse_ts(plan["exit_by"])
        if not covers(cal, now, out):
            return False, "no verified calendar covers now to exit_by; unknown is not quiet"
        high = [e for e in events_between(cal, now - timedelta(days=1), out) if e["impact"] == "HIGH"]
        gap = timedelta(minutes=rules["news"]["blackout_minutes"])
        near = [e["name"] for e in high if abs(parse_ts(e["timestamp"]) - now) <= gap]
        if near:
            return False, f"blackout around {', '.join(near)}"
        ahead = sorted({e["name"] for e in high if parse_ts(e["timestamp"]) >= now})
        missed = [n for n in ahead if n not in plan.get("acknowledged_events", [])]
        if missed:
            return False, f"holds through unacknowledged HIGH events: {', '.join(missed)}"
        return True, "holds through " + ", ".join(ahead) if ahead else "no HIGH events before exit_by"

    @check("10 Daily goal")
    def _():
        goal = acct["day_start_equity"] * risk["daily_goal_pct"] / 100
        done = acct["pnl_today"]
        return goal <= 0 or done < goal, f"{done:+.2f} today; done for the day at {goal:+.2f}"

    @check("11 Max trades")
    def _():
        n, cap = acct["trades_today"], risk["max_trades_per_day"]
        return n < cap, f"{n} already today, limit {cap:g}"

    @check("12 Your rules")
    def _():
        entry, stop, _t = levels()
        shares = number(plan["shares"], "trade size")
        eq, bad = acct["equity"], []
        at_risk = abs(entry - stop) * shares
        cost = round_trip_cost(rules, shares, entry)
        if acct["pnl_today"] <= -acct["day_start_equity"] * risk["daily_loss_limit_pct"] / 100:
            bad.append("daily loss limit hit")
        if acct["loss_streak_today"] >= risk["max_consecutive_losses"]:
            bad.append(f"{acct['loss_streak_today']} losses in a row today")
        if acct["drawdown_pct"] >= risk["max_drawdown_pct"]:
            bad.append(f"drawdown {acct['drawdown_pct']:.1f}%: stop and review")
        if len(acct["open"]) >= risk["max_open_trades"]:
            bad.append(f"{len(acct['open'])} trades already open")
        if acct["open_risk"] + at_risk + cost > eq * risk["max_open_risk_pct"] / 100 + 1e-9:
            bad.append("total open risk over the cap")
        held = sum(t["price"] * t["shares"] for t in acct["open"])
        if held + entry * shares > eq * risk["max_position_pct"] / 100 + 1e-9:
            bad.append("total position value over the cap")
        if at_risk and 100 * cost / at_risk > risk["max_cost_pct_of_risk"]:
            bad.append(f"costs are {100 * cost / at_risk:.0f}% of the money at risk")
        return not bad, "; ".join(bad) or "loss, streak, drawdown, exposure and cost limits all clear"

    checks = [{"check": k, "ok": bool(ok), "detail": why} for k, (ok, why) in results.items()]
    return {"verdict": "PAPER-GO" if all(c["ok"] for c in checks) else "NO-GO", "checks": checks, "plan": plan}


def save_plan(desk: Desk, plan: dict, now: datetime, account_state: dict, evidence: str,
              context: list[dict] | None = None) -> dict:
    result = evaluate(plan, desk.rules(), account_state, load_calendar(desk), now)
    result["evidence"] = evidence
    result["context"] = context or []     # what other agents said; never part of the verdict
    body = json.dumps(result["plan"], sort_keys=True) + now.isoformat()
    result["id"] = f"P{now:%Y%m%d}-{hashlib.sha256(body.encode()).hexdigest()[:6]}"
    result["created"] = now.isoformat()
    path = desk.path("plans", f"{result['id']}.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def load_plan(desk: Desk, plan_id: str | None) -> dict:
    """A saved plan, whatever its verdict, but only if its levels are usable."""
    if not plan_id or "/" in plan_id or "\\" in plan_id:
        raise DeskError("give the plan id that `plan` printed")
    saved = load_json(desk.path("plans", f"{plan_id}.json"))
    p = saved["plan"]
    try:
        for value, name in ((p["entry"]["price"], "entry"), (p["stop"], "stop"), (p["target"], "target")):
            number(value, name)
        parse_ts(p["enter_by"]), parse_ts(p["exit_by"])
        usable = p["direction"] in ("long", "short") and p["entry"]["trigger"] in TRIGGERS \
            and isinstance(p["symbol"], str) and isinstance(p["setup"], dict)
    except (KeyError, TypeError, DeskError) as exc:
        raise DeskError(f"plan {plan_id} is incomplete: {exc}") from exc
    if not usable:
        raise DeskError(f"plan {plan_id} is incomplete")
    return saved
