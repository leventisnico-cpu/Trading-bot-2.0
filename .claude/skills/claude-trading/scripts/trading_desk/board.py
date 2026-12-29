"""The message board: how the ten agents talk to each other.

One append-only log, handoffs.jsonl. An agent posts what another agent needs;
the receiver reads its inbox, acts and marks the message done. Nothing here can
change a rule or a verdict: messages inform, the 12 checks decide.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta

from .common import NY, Desk, DeskError, parse_ts

AGENTS = {
    "planner": 1, "alerts": 2, "replay": 3, "calendar": 4, "movers": 5,
    "research": 6, "scanner": 7, "analytics": 8, "bigmoney": 9, "journal": 10,
}

# topic: (from, to, what the receiver does with it). The whole wiring of the desk.
ROUTES = {
    "event_ahead": ("calendar", ("alerts", "research"), "warn before it; put it in the morning note"),
    "gap": ("scanner", ("movers", "research", "planner"), "find the cause; note it; show it beside a plan"),
    "big_move": ("movers", ("research",), "find what caused it"),
    "cause": ("movers", ("research", "planner"), "note it; show it beside a plan"),
    "filing": ("bigmoney", ("research", "planner"), "context for the note and for a plan"),
    "note": ("research", ("planner",), "show the morning's facts beside a plan"),
    "plan_ready": ("planner", ("alerts",), "arm the entry alerts"),
    "needs_test": ("planner", ("replay",), "replay the setup on past days"),
    "tested": ("replay", ("planner",), "show the result beside the next plan"),
    "entry_hit": ("alerts", ("planner", "journal"), "check the plan again; log the fill if there was one"),
    "exit_hit": ("alerts", ("journal",), "log the exit"),
    "trade_opened": ("journal", ("alerts",), "arm stop, target and time limit"),
    "trade_closed": ("journal", ("analytics",), "recompute the numbers"),
    "idea": ("journal", ("replay",), "write it as a mechanical setup and test it"),
    "lesson": ("analytics", ("planner", "research"), "show the track record beside the next plan"),
}


def messages(desk: Desk) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for rec in desk.read("handoffs"):
        if rec["event"] == "post":
            out[rec["id"]] = dict(rec, done=None)
        else:
            out[rec["id"]]["done"] = rec
    return out


def end_of_day(now: datetime, days: int = 0) -> str:
    return datetime.combine(now.astimezone(NY).date() + timedelta(days=days), time(23, 59), NY).isoformat()


def post(desk: Desk, now: datetime, topic: str, text: str, *, ref: str, symbol: str | None = None,
         expires: str | None = None, to: tuple[str, ...] | None = None, **data) -> list[dict]:
    """Send to every agent on the topic's route. The same news about the same
    thing is sent once; changed news replaces what is still unread."""
    if topic not in ROUTES:
        raise DeskError(f"unknown topic {topic!r}; routes: {', '.join(ROUTES)}")
    sender, receivers, _ = ROUTES[topic]
    book, sent = messages(desk), []
    n = len(book)
    for receiver in to or receivers:
        if receiver not in receivers:
            raise DeskError(f"{topic} does not go to {receiver}")
        same = [m for m in book.values() if (m["topic"], m["to"], m["ref"]) == (topic, receiver, ref)]
        if same and same[-1]["text"] == text and same[-1]["data"] == data:
            continue
        for m in same:
            if not m["done"]:
                done(desk, now, m["id"], "replaced by newer news")
        n += 1
        rec = {"event": "post", "id": f"M{n:04d}", "ts": now.isoformat(), "from": sender, "to": receiver,
               "topic": topic, "text": text, "symbol": symbol, "ref": ref, "expires": expires, "data": data}
        desk.append("handoffs", rec)
        sent.append(rec)
    return sent


def done(desk: Desk, now: datetime, message_id: str, outcome: str) -> dict:
    m = messages(desk).get(message_id)
    if m is None:
        raise DeskError(f"no message {message_id}")
    if m["done"]:
        raise DeskError(f"{message_id} is already done: {m['done']['outcome']}")
    rec = {"event": "done", "id": message_id, "ts": now.isoformat(), "outcome": outcome}
    desk.append("handoffs", rec)
    return rec


def inbox(desk: Desk, agent: str, now: datetime, *, topic: str | None = None,
          symbol: str | None = None) -> list[dict]:
    """Unread, unexpired messages. With a symbol, market-wide ones come too."""
    if agent not in AGENTS:
        raise DeskError(f"agent must be one of {', '.join(AGENTS)}")
    return [m for m in messages(desk).values()
            if m["to"] == agent and not m["done"] and parse_ts(m["ts"]) <= now
            and (not m["expires"] or now <= parse_ts(m["expires"]))
            and (topic is None or m["topic"] == topic)
            and (symbol is None or m["symbol"] in (None, symbol))]


def finish(desk: Desk, now: datetime, topic: str, ref: str, outcome: str) -> None:
    """Close every open message about something that has now happened."""
    for m in messages(desk).values():
        if m["topic"] == topic and m["ref"] == ref and not m["done"]:
            done(desk, now, m["id"], outcome)


def line(m: dict) -> str:
    return f"{m['id']}  {m['from']} -> {m['to']}  [{m['topic']}] {m['text']}"
