"""Agent 2: price and time alerts. Notifications only: an alert is not a stop order."""
from __future__ import annotations

from datetime import datetime, timedelta

from .common import Desk, DeskError, number, parse_ts

KINDS = ("above", "below", "move_pct", "time")
QUOTE_MAX_AGE = timedelta(minutes=20)
CLOCK_SKEW = timedelta(minutes=2)


def active(desk: Desk) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for rec in desk.read("alerts"):
        if rec["event"] == "add":
            out[rec["id"]] = rec
        else:
            out.pop(rec["id"], None)
    return out


def add(desk: Desk, now: datetime, *, kind: str, label: str, symbol: str | None = None,
        value: float | None = None, at: str | None = None, expires: str | None = None, **links) -> dict:
    if kind not in KINDS:
        raise DeskError(f"alert kind must be one of {KINDS}")
    if kind == "time":
        if not at:
            raise DeskError("a time alert needs --at")
        parse_ts(at)
    else:
        if not symbol:
            raise DeskError(f"a {kind} alert needs --symbol")
        value = number(value, "alert value")
    if expires:
        parse_ts(expires)
    seq = sum(r["event"] == "add" for r in desk.read("alerts")) + 1
    rec = {"event": "add", "id": f"A{seq:04d}", "ts": now.isoformat(), "kind": kind, "label": label,
           "symbol": symbol.upper() if symbol else None, "value": value, "at": at, "expires": expires, **links}
    desk.append("alerts", rec)
    return rec


def cancel(desk: Desk, now: datetime, *, alert_id: str | None = None, plan_id: str | None = None,
           trade_id: str | None = None) -> list[str]:
    hit = [a["id"] for a in active(desk).values()
           if a["id"] == alert_id or (plan_id and a.get("plan_id") == plan_id)
           or (trade_id and a.get("trade_id") == trade_id)]
    if alert_id and not hit:
        raise DeskError(f"no active alert {alert_id}")
    for i in hit:
        desk.append("alerts", {"event": "cancel", "id": i, "ts": now.isoformat()})
    return hit


def for_plan(desk: Desk, saved: dict, now: datetime) -> list[dict]:
    """Entry alerts, only for a plan that passed."""
    if saved["verdict"] != "PAPER-GO":
        raise DeskError(f"plan {saved['id']} is {saved['verdict']}; no entry alert for it")
    p, pid = saved["plan"], saved["id"]
    if any(a.get("plan_id") == pid for a in active(desk).values()):
        raise DeskError(f"plan {pid} already has alerts")
    kind = "above" if p["entry"]["trigger"] == "at_or_above" else "below"
    return [
        add(desk, now, kind=kind, symbol=p["symbol"], value=p["entry"]["price"], expires=p["enter_by"],
            label=f"{p['symbol']} hits your entry price", plan_id=pid),
        add(desk, now, kind="time", at=p["enter_by"], label=f"entry window for {pid} is over", plan_id=pid),
    ]


def for_trade(desk: Desk, t: dict, now: datetime) -> None:
    long = t["direction"] == "long"
    link = {"trade_id": t["id"], "symbol": t["symbol"]}
    add(desk, now, kind="below" if long else "above", value=t["stop"], label=f"{t['id']} stop level hit", **link)
    if t["target"]:
        add(desk, now, kind="above" if long else "below", value=t["target"],
            label=f"{t['id']} profit target hit", **link)
    if t["exit_by"]:
        add(desk, now, kind="time", at=t["exit_by"], label=f"{t['id']} time limit reached", **link)


def check(desk: Desk, quotes: dict, now: datetime) -> dict:
    """Fire each alert at most once. Anything that could not be judged is
    reported as such: silence must always mean 'checked, not hit'."""
    fired, blind, quiet, expired = [], [], [], []
    for a in active(desk).values():
        if a["expires"] and now > parse_ts(a["expires"]):
            desk.append("alerts", {"event": "expired", "id": a["id"], "ts": now.isoformat()})
            expired.append(a["id"])
            continue
        if a["kind"] == "time":
            hit, seen = now >= parse_ts(a["at"]), f"due {a['at']}"
        else:
            q = quotes.get(a["symbol"])
            try:
                if q is None:
                    raise DeskError("no quote")
                price, age = number(q.get("price"), "price"), now - parse_ts(q.get("asof"))
                if age > QUOTE_MAX_AGE or age < -CLOCK_SKEW:
                    raise DeskError(f"quote is from {q['asof']}")
                if a["kind"] == "move_pct":
                    move = 100 * (price / number(q.get("prev_close"), "prev_close") - 1)
                    hit, seen = abs(move) >= a["value"], f"{move:+.2f}% on the day"
                else:
                    hit = price >= a["value"] if a["kind"] == "above" else price <= a["value"]
                    seen = f"price {price:g}, level {a['value']:g}"
            except DeskError as exc:
                blind.append({"id": a["id"], "label": a["label"], "why": str(exc)})
                continue
        if hit:
            desk.append("alerts", {"event": "fired", "id": a["id"], "ts": now.isoformat(), "seen": seen})
            fired.append({"id": a["id"], "label": a["label"], "seen": seen})
        else:
            quiet.append(a["id"])
    return {"fired": fired, "not_checked": blind, "quiet": quiet, "expired": expired}


def pine(saved: dict) -> str:
    """TradingView indicator that draws the plan and exposes its alerts."""
    p = saved["plan"]
    entry_op = ">=" if p["entry"]["trigger"] == "at_or_above" else "<="
    stop_op, tgt_op = ("<=", ">=") if p["direction"] == "long" else (">=", "<=")
    return f"""//@version=6
// Plan {saved['id']} for {p['symbol']} ({p['direction']}). Draws levels and offers alerts. Places no orders.
indicator("Desk plan {saved['id']}", overlay = true)
entry = {p['entry']['price']}
stopLevel = {p['stop']}
target = {p['target']}
rightChart = syminfo.ticker == "{p['symbol'].replace('-', '')}"
plot(rightChart ? entry : na, "Entry", color.blue)
plot(rightChart ? stopLevel : na, "Stop", color.red)
plot(rightChart ? target : na, "Target", color.green)
alertcondition(rightChart and close {entry_op} entry, "Entry", "{p['symbol']} hit the planned entry")
alertcondition(rightChart and close {stop_op} stopLevel, "Stop", "{p['symbol']} hit the planned stop")
alertcondition(rightChart and close {tgt_op} target, "Target", "{p['symbol']} hit the planned target")
"""
