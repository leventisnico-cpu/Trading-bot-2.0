"""What each agent tells the others, and what a receiver does without being asked.

`tell_*` turn an agent's result into messages. `react` lets receivers act on the
ones that need only arithmetic. Everything that needs research or a person's
answer stays open on the board.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from . import alerts, board, book, planner, replay
from .common import Desk, DeskError, parse_ts, rules_for

CAUSE_LABELS = ("Confirmed", "Plausible", "Unexplained")


# ---------------------------------------------------------------- senders
def tell_calendar(desk: Desk, cal: dict, now: datetime) -> None:
    ahead = {f"{e['name']} {e['timestamp']}": e for e in cal["events"]
             if e["impact"] == "HIGH" and parse_ts(e["timestamp"]) > now}
    # A moved or cancelled event must not leave its old warning behind.
    for m in list(board.messages(desk).values()):
        if m["topic"] == "event_ahead" and m["ref"] not in ahead and not m["done"]:
            board.done(desk, now, m["id"], "no longer on the calendar")
    for a in list(alerts.active(desk).values()):
        if a.get("event_ref") and a["event_ref"] not in ahead:
            alerts.cancel(desk, now, alert_id=a["id"])
    for ref, e in ahead.items():
        board.post(desk, now, "event_ahead", f"{e['name']}, {parse_ts(e['timestamp']):%a %b %d %H:%M} ET",
                   ref=ref, expires=e["timestamp"], at=e["timestamp"], url=e["source"])


def tell_scan(desk: Desk, result: dict, now: datetime) -> None:
    for r in result["ranked"]:
        if r["note"] == "unusual":
            board.post(desk, now, "gap", f"{r['symbol']} {r['gap_pct']:+.2f}% from the last close, "
                       f"{r['times_normal']} times a normal day", ref=f"{r['symbol']} {now:%Y-%m-%d}",
                       symbol=r["symbol"], expires=board.end_of_day(now))


def tell_movers(desk: Desk, symbol: str, moves: list[dict], now: datetime) -> None:
    explained = {m["ref"] for m in board.messages(desk).values() if m["topic"] == "cause"}
    for m in moves:
        ref, day = f"{symbol} {m['date']}", datetime.fromisoformat(m["date"]).date()
        if (m["times_normal"] or 0) >= 1 and (now.date() - day).days <= 7 and ref not in explained:
            hint = f"; scheduled that day: {', '.join(m['scheduled'])}" if m.get("scheduled") else ""
            board.post(desk, now, "big_move", f"{symbol} {m['move_pct']:+.2f}% on {m['date']}, "
                       f"{m['times_normal']} times a normal day{hint}", ref=ref, symbol=symbol,
                       expires=board.end_of_day(now, 7))


def tell_causes(desk: Desk, records: list[dict], now: datetime) -> list[dict]:
    """Researched causes. A cause that came after the move is refused."""
    if not isinstance(records, list):
        raise DeskError("a causes file holds a list")
    ready = []
    for i, r in enumerate(records):
        for key in ("symbol", "date", "cause", "label"):
            if not isinstance(r, dict) or not r.get(key):
                raise DeskError(f"cause {i} is missing {key}")
        if r["label"] not in CAUSE_LABELS:
            raise DeskError(f"cause {i}: label must be one of {', '.join(CAUSE_LABELS)}")
        if r["label"] != "Unexplained":
            if not r.get("url"):
                raise DeskError(f"cause {i} needs the url it came from")
            try:
                day = datetime.fromisoformat(r["date"]).date()
            except ValueError as exc:
                raise DeskError(f"cause {i}: date must be YYYY-MM-DD") from exc
            if r["label"] == "Confirmed" and not (r.get("move_began") and r.get("news_time")):
                raise DeskError(f"cause {i}: Confirmed needs news_time and move_began")
            if r.get("news_time") and (parse_ts(r["news_time"]).date() > day or r.get("move_began")
                                       and parse_ts(r["news_time"]) > parse_ts(r["move_began"])):
                raise DeskError(f"cause {i} came after the move, so it did not cause it")
        ready.append(r)
    sent = []
    for r in ready:
        ref = f"{r['symbol'].upper()} {r['date']}"
        sent += board.post(desk, now, "cause", f"{ref}: {r['cause']} ({r['label']})", ref=ref,
                           symbol=r["symbol"].upper(), expires=board.end_of_day(now, 3), url=r.get("url"))
        for topic in ("gap", "big_move"):
            for m in board.messages(desk).values():
                if m["topic"] == topic and m["ref"] == ref and m["to"] in ("movers", "research") and not m["done"]:
                    board.done(desk, now, m["id"], f"cause found: {r['label']}")
    return sent


def tell_filings(desk: Desk, matches: list[dict], now: datetime) -> None:
    for r in matches:
        board.post(desk, now, "filing", f"{r['who']}, {r['symbol']}: {r['action']} ({r['source']}), "
                   f"{r['days_since_trade']} days old, {r['use']}", symbol=r["symbol"],
                   ref=f"{r['url']} {r['symbol']} {r['who']} {r['source']}",
                   expires=board.end_of_day(now, 7), url=r["url"], limits=r["limits"])


def tell_note(desk: Desk, note: dict, now: datetime) -> dict:
    """The morning note. Every bullet has a source, or it does not go out."""
    if not isinstance(note, dict) or not note.get("key_event") or not isinstance(note.get("bullets"), list):
        raise DeskError("a note needs key_event and a list of bullets")
    for i, b in enumerate(note["bullets"]):
        for key in ("text", "url", "asof"):
            if not isinstance(b, dict) or not b.get(key):
                raise DeskError(f"note bullet {i} is missing {key}")
        parse_ts(b["asof"])
    text = f"Key event: {note['key_event']}. " + " ".join(b["text"].rstrip(".") + "." for b in note["bullets"])
    if note.get("not_verified"):
        text += f" Not verified: {note['not_verified']}"
    board.post(desk, now, "note", text, ref="morning note", expires=board.end_of_day(now),
               bullets=note["bullets"])
    used = [m for m in board.inbox(desk, "research", now) if m["topic"] not in ("big_move", "event_ahead")]
    for m in used:                    # an unexplained move stays open until its cause is posted
        board.done(desk, now, m["id"], "in the morning note")
    return {"note": text, "messages_used": [m["id"] for m in used]}


def tell_plan(desk: Desk, saved: dict, now: datetime) -> None:
    if saved["verdict"] != "PAPER-GO":
        return
    p, pid = saved["plan"], saved["id"]
    board.post(desk, now, "plan_ready", f"{pid} {p['symbol']} passed all 12 checks", ref=pid,
               symbol=p["symbol"], expires=p["enter_by"])
    if saved["evidence"].startswith("UNTESTED"):
        board.post(desk, now, "needs_test", f"{pid} {p['symbol']}: {saved['evidence']}", ref=pid,
                   symbol=p["symbol"], expires=p["enter_by"])


def tell_replay(desk: Desk, result: dict, key: str, now: datetime) -> None:
    s = result["setup"]
    board.post(desk, now, "tested", f"{result['symbol']} {result['direction']} {s['name']}, stop "
               f"{result['stop_pct']:g}%, target {result['target_pct']:g}%: {result['verdict']}, {result['trades']} "
               f"trades, {result.get('expectancy_r', 0):+.3f}R each", ref=key, symbol=result["symbol"],
               expires=board.end_of_day(now, 30))
    for m in board.inbox(desk, "replay", now, topic="needs_test"):
        plan = planner.load_plan(desk, m["ref"])["plan"]
        if not replay.evidence_for(desk, plan, now).startswith("UNTESTED"):
            board.done(desk, now, m["id"], result["verdict"])


def tell_alerts(desk: Desk, before: dict[str, dict], result: dict, quotes: dict, now: datetime) -> None:
    """`before` is the armed list as it stood before the check fired any."""
    for f in result["fired"]:
        a = before[f["id"]]
        if a.get("trade_id"):
            board.post(desk, now, "exit_hit", f"{a['label']} ({f['seen']}). Closed at the broker? Log it.",
                       ref=a["trade_id"], symbol=a["symbol"])
        elif a.get("plan_id") and a["kind"] != "time":
            board.post(desk, now, "entry_hit", f"{a['label']} ({f['seen']})", ref=a["plan_id"], symbol=a["symbol"],
                       expires=a["expires"], to=("planner",), price=quotes[a["symbol"]]["price"])


def tell_open(desk: Desk, t: dict, now: datetime) -> None:
    if t["plan_id"]:
        board.finish(desk, now, "entry_hit", t["plan_id"], f"filled as {t['id']}")
    board.post(desk, now, "trade_opened", f"{t['id']} {t['symbol']} {t['direction']} at {t['price']:g}",
               ref=t["id"], symbol=t["symbol"])


def tell_close(desk: Desk, trade_id: str, rec: dict, now: datetime) -> None:
    symbol = book.trades(desk)[trade_id]["symbol"]
    board.finish(desk, now, "exit_hit", trade_id, f"closed at {rec['price']:g}")
    board.post(desk, now, "trade_closed", f"{trade_id} {symbol} {rec['r']:+.2f}R ({rec['reason']})", ref=trade_id,
               symbol=symbol)
    if rec["ideas"].strip():
        board.post(desk, now, "idea", f"From {trade_id}: {rec['ideas'].strip()}", ref=trade_id, symbol=symbol)


# ---------------------------------------------------------------- receivers
def _warn_before_event(desk, m, now):
    minutes = desk.rules()["news"]["blackout_minutes"]
    at = parse_ts(m["data"]["at"]) - timedelta(minutes=minutes)
    if at <= now:
        return "too close to arm a warning"
    a = alerts.add(desk, now, kind="time", at=at.isoformat(), expires=m["data"]["at"], event_ref=m["ref"],
                   label=f"{m['text']}: no new entries from now until {minutes:g} minutes after it")
    return f"armed {a['id']}"


def _arm_entry(desk, m, now):
    if any(a.get("plan_id") == m["ref"] for a in alerts.active(desk).values()):
        return "already armed"
    made = alerts.for_plan(desk, planner.load_plan(desk, m["ref"]), now)
    return "armed " + ", ".join(a["id"] for a in made)


def _check_again(desk, m, now):
    """Hours can pass between a plan and its price. Judge it on what is true now."""
    plan, rules = planner.load_plan(desk, m["ref"])["plan"], desk.rules()
    acct, price = book.account(desk, rules, now), m["data"]["price"]
    # A price past the entry risks more per share, so the size may shrink, never grow.
    shares = min(plan["shares"], planner.max_shares(rules_for(rules, plan["symbol"]), acct["equity"], price,
                                                   plan["stop"], acct["open_risk"]))
    plan = dict(plan, entry=dict(plan["entry"], price=price), shares=shares)
    res = planner.evaluate(plan, rules, acct, planner.load_calendar(desk), now)
    bad = [c["check"] for c in res["checks"] if not c["ok"]]
    outcome = f"now NO-GO ({'; '.join(bad)}): do not enter" if bad else f"still PAPER-GO, {shares:g} shares at most"
    board.post(desk, now, "entry_hit", f"{m['text']}. {m['ref']} is {outcome}." +
               ("" if bad else " If a paper order filled, log it."), ref=m["ref"], symbol=m["symbol"],
               expires=m["expires"], to=("journal",), price=price, shares=shares, still_go=not bad)
    return outcome


def _watch_trade(desk, m, now):
    n = sum(a.get("trade_id") == m["ref"] for a in alerts.active(desk).values())
    return f"{n} exit alerts armed"


def _recompute(desk, m, now):
    s = book.analytics(desk)
    board.post(desk, now, "lesson", f"{s['trades']} closed, {s['expectancy_r']:+.2f}R each, rules followed "
               f"{s['rules_followed_pct']:g}%. {s['reading']}", ref="track record")
    return f"{s['trades']} trades counted"


REACTIONS = {
    ("alerts", "event_ahead"): _warn_before_event,
    ("alerts", "plan_ready"): _arm_entry,
    ("alerts", "trade_opened"): _watch_trade,
    ("planner", "entry_hit"): _check_again,
    ("analytics", "trade_closed"): _recompute,
}


def react(desk: Desk, now: datetime) -> list[dict]:
    """Run every automatic reaction until none is left. Returns what was handled."""
    handled = []
    while True:
        todo = [(m, fn) for (agent, topic), fn in REACTIONS.items()
                for m in board.inbox(desk, agent, now, topic=topic)]
        if not todo:
            return handled
        for m, fn in todo:
            try:
                outcome = fn(desk, m, now)
            except DeskError as exc:
                # Closed so it cannot jam the desk; the command exits 2 and says so.
                outcome = f"FAILED: {exc}"
            handled.append(dict(m, done=board.done(desk, now, m["id"], outcome)))


def waiting(desk: Desk, now: datetime) -> list[dict]:
    """Messages that need research or the user: nobody can act on them by arithmetic."""
    jobs = {("movers", "gap"), ("research", "big_move"), ("replay", "needs_test"), ("replay", "idea"),
            ("journal", "entry_hit"), ("journal", "exit_hit")}
    return [m for agent in board.AGENTS for m in board.inbox(desk, agent, now) if (agent, m["topic"]) in jobs]


def context(desk: Desk, symbol: str, now: datetime) -> list[dict]:
    """What the other agents have to say about this symbol, for the planner."""
    return [{"id": m["id"], "from": m["from"], "text": m["text"], "url": m["data"].get("url")}
            for m in board.inbox(desk, "planner", now, symbol=symbol)]
