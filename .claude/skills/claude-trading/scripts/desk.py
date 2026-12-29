#!/usr/bin/env python3
"""Claude trading desk: one command line for the ten desk agents.

Plans, measures and records. It has no broker connection and cannot place an
order. Exit codes: 0 done, 1 refused by the rules (NO-GO), 2 bad input.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from trading_desk import alerts, board, book, feed, market, planner, relay, replay  # noqa: E402
from trading_desk.common import Desk, DeskError, load_bars, load_json, now_ny, number, parse_ts  # noqa: E402


def show(obj) -> None:
    print(obj if isinstance(obj, str) else json.dumps(obj, indent=2))


def cmd_init(desk, a, now):
    created = desk.init(number(a.equity, "equity") if a.equity is not None else 0)
    print(f"{'Created' if created else 'Kept existing'} {desk.path('rules.toml')}: "
          f"equity {desk.rules()['account']['equity']:g}. Check [costs] against your broker.")
    if not desk.rules()["account"]["equity"]:
        print("Every plan is refused until [account] equity is set there.")
    elif not created and a.equity is not None:
        print("--equity ignored: rules already exist, edit them there.")


def cmd_plan(desk, a, now):
    plan, rules = load_json(a.file), desk.rules()
    if not isinstance(plan, dict):
        raise DeskError("a plan file holds one JSON object")
    if isinstance(plan.get("symbol"), str):
        plan["symbol"] = plan["symbol"].upper()
    acct = book.account(desk, rules, now)
    evidence = replay.evidence_for(desk, plan, now)
    if evidence.startswith("UNTESTED: run") \
            and planner.evaluate(plan, rules, acct, planner.load_calendar(desk), now)["verdict"] == "PAPER-GO" \
            and (bars := feed.history(desk, plan["symbol"])):
        # Only a plan worth testing is tested: every variant raises the bar for all.
        tested = replay.run_logged(desk, bars, now, **replay.plan_params(plan, now))
        relay.tell_replay(desk, tested, tested["key"], now)
        evidence = replay.evidence_for(desk, plan, now)
    res = planner.save_plan(desk, plan, now, acct, evidence, relay.context(desk, str(plan.get("symbol")), now))
    relay.tell_plan(desk, res, now)
    print(f"{res['id']}: {res['verdict']}")
    for c in res["checks"]:
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {c['check']}: {c['detail']}")
    print(f"  Evidence  {res['evidence']}")
    for m in res["context"]:
        print(f"  From {m['from']}  {m['text']}" + (f"  {m['url']}" if m["url"] else ""))
    return 0 if res["verdict"] == "PAPER-GO" else 1


def check_alerts(desk, quotes, now):
    armed = alerts.active(desk)
    res = alerts.check(desk, quotes, now)
    relay.tell_alerts(desk, armed, res, quotes, now)
    return res


def bars_for(desk, path, symbol):
    """The file the user gave, or the history `fetch` saved."""
    if path:
        return load_bars(path, symbol)
    bars = feed.history(desk, symbol) if symbol else None
    if bars is None:
        raise DeskError("no prices: give --bars, or run `fetch` first" + ("" if symbol else " and give --symbol"))
    return bars


def cmd_alert(desk, a, now):
    if a.action == "add":
        label = a.label or f"{a.symbol or ''} {a.kind} {a.value or a.at}".strip()
        show(alerts.add(desk, now, kind=a.kind, symbol=a.symbol, value=a.value, at=a.at, label=label,
                        expires=a.expires))
    elif a.action == "from-plan":
        show(alerts.for_plan(desk, planner.load_plan(desk, a.plan), now))
    elif a.action == "pine":
        show(alerts.pine(planner.load_plan(desk, a.plan)))
    elif a.action == "check":
        show(check_alerts(desk, load_json(a.quotes) if a.quotes else feed.quotes(desk), now))
    elif a.action == "cancel":
        if not a.id:
            raise DeskError("alert cancel needs --id")
        show({"cancelled": alerts.cancel(desk, now, alert_id=a.id)})
    else:
        show(list(alerts.active(desk).values()))


def cmd_replay(desk, a, now):
    if a.plan:
        kw = replay.plan_params(planner.load_plan(desk, a.plan)["plan"], now)
    else:
        if not (a.symbol and a.setup and a.stop_pct and a.target_pct and a.max_bars):
            raise DeskError("give --plan, or all of --symbol --setup --stop-pct --target-pct --max-bars")
        setup = {k: v for k, v in (("name", a.setup), ("lookback", a.lookback), ("down_bars", a.down_bars))
                 if v is not None}
        kw = {"symbol": a.symbol.upper(), "direction": a.direction, "setup": setup, "max_bars": a.max_bars,
              "stop_pct": a.stop_pct / 100, "target_pct": a.target_pct / 100}
    bars = bars_for(desk, a.bars, kw["symbol"])
    if a.plan and bars.intraday:
        raise DeskError("a plan's time limit is in days: replay it on daily bars, "
                        "or give explicit parameters with --max-bars for intraday bars")
    res = replay.run_logged(desk, bars, now, **kw)
    relay.tell_replay(desk, res, res["key"], now)
    show(res)


def cmd_calendar(desk, a, now):
    if a.action == "set":
        if not a.file:
            raise DeskError("calendar set needs a file")
        cal = planner.save_calendar(desk, a.file)
        relay.tell_calendar(desk, cal, now)
        show(f"Saved {len(cal['events'])} events, verified {cal['verified_from']} to {cal['verified_through']}.")
        return
    cal, end = planner.load_calendar(desk), now + timedelta(days=a.days)
    if cal:
        for e in planner.events_between(cal, now, end):
            print(f"{parse_ts(e['timestamp']):%a %b %d %H:%M ET}  {e['impact']:<6}  {e['name']}  ({e['source']})")
    if not planner.covers(cal, now, end):
        print(f"INCOMPLETE: no verified calendar covers all of the next {a.days} days. Unknown is not quiet.")


def find_moves(desk, bars, symbol, now, top, last):
    """Big days, with what the calendar had scheduled on each as a place to start looking."""
    moves, cal = market.movers(bars, top=top, last=last), planner.load_calendar(desk)
    for m in moves:
        names = [e["name"] for e in cal["events"] if parse_ts(e["timestamp"]).date().isoformat() == m["date"]] \
            if cal else []
        if names:
            m["scheduled"] = names
    relay.tell_movers(desk, symbol, moves, now)
    return moves


def cmd_movers(desk, a, now):
    if a.causes:
        show([board.line(m) for m in relay.tell_causes(desk, load_json(a.causes), now)])
        return
    if not a.symbol:
        raise DeskError("movers needs --symbol, so the research agent knows what moved")
    symbol = a.symbol.upper()
    show(find_moves(desk, bars_for(desk, a.bars, symbol), symbol, now, a.top, a.last))


def scan_market(desk, quotes, history, now):
    watch, cal = desk.rules()["universe"]["symbols"], planner.load_calendar(desk)
    for sym in watch:
        if sym not in history and (bars := feed.history(desk, sym)):
            history[sym] = bars
    res = market.scan(quotes, watch, now, history)
    end = parse_ts(board.end_of_day(now))
    res["events_left_today"] = [e["name"] for e in planner.events_between(cal, now, end)] \
        if planner.covers(cal, now, end) else "unknown: no verified calendar for today"
    relay.tell_scan(desk, res, now)
    return res


def cmd_scan(desk, a, now):
    history = {}
    for item in a.bars or []:
        sym, _, path = item.partition("=")
        if not path:
            raise DeskError("--bars takes SYMBOL=file.csv")
        history[sym.upper()] = load_bars(path, sym)
    show(scan_market(desk, load_json(a.quotes) if a.quotes else feed.quotes(desk), history, now))


def cmd_flow(desk, a, now):
    res = market.big_money(load_json(a.file), desk.rules()["universe"]["symbols"], now.date())
    relay.tell_filings(desk, res, now)
    show(res)


def cmd_journal(desk, a, now):
    if a.action == "open":
        rec = book.open_trade(desk, now=now, price=a.price, shares=a.shares, plan_id=a.plan, symbol=a.symbol,
                              direction=a.direction, stop=a.stop, emotion=a.emotion)
        relay.tell_open(desk, rec, now)
    elif a.action == "close":
        rec = book.close_trade(desk, a.id, now=now, price=a.price, reason=a.reason, fees=a.fees,
                               emotion=a.emotion, worked=a.worked, repeat=a.repeat, ideas=a.ideas, chart=a.chart)
        relay.tell_close(desk, a.id, rec, now)
    else:
        rec = list(book.trades(desk).values())
    show(rec)


def cmd_stats(desk, a, now):
    show(book.analytics(desk))


def brief(desk, now):
    """The numbers half of the morning note, and what the other agents reported."""
    rules = desk.rules()
    acct, r, cal = book.account(desk, rules, now), rules["risk"], planner.load_calendar(desk)
    end = now + timedelta(days=1)
    return {
        "as_of": now.isoformat(), "equity": round(acct["equity"], 2), "drawdown_pct": round(acct["drawdown_pct"], 2),
        "pnl_today": round(acct["pnl_today"], 2),
        "trades_left_today": max(0, int(r["max_trades_per_day"]) - acct["trades_today"]),
        "open_trades": [{k: t[k] for k in ("id", "symbol", "direction", "price", "stop", "target", "exit_by")}
                        for t in acct["open"]],
        "active_alerts": [x["label"] for x in alerts.active(desk).values()],
        "calendar_verified_next_24h": planner.covers(cal, now, end),
        "events_next_24h": planner.events_between(cal, now, end) if cal else [],
        "from_other_agents": [board.line(m) for m in board.inbox(desk, "research", now)],
        "waiting_for_someone": [board.line(m) for m in relay.waiting(desk, now)],
    }


def cmd_brief(desk, a, now):
    show(brief(desk, now))


def cmd_note(desk, a, now):
    show(relay.tell_note(desk, load_json(a.file), now))


def cmd_fetch(desk, a, now):
    res = feed.refresh(desk, desk.rules()["universe"]["symbols"], now)
    show(res)
    return 2 if res["failed"] else 0


def cmd_cycle(desk, a, now):
    """Every agent that can work without research, in the order they feed each other."""
    rules = desk.rules()
    got = feed.refresh(desk, rules["universe"]["symbols"], now)
    fired = check_alerts(desk, got["quotes"], now)
    relay.react(desk, now)
    moves = {s: find_moves(desk, feed.history(desk, s), s, now, 3, 5) for s in got["quotes"]}
    scanned = scan_market(desk, got["quotes"], {}, now)
    relay.react(desk, now)
    show({"no_prices_for": got["failed"], "alerts": fired, "moves_last_5_days": moves, "scan": scanned,
          "brief": brief(desk, now)})
    return 2 if got["failed"] else 0


def cmd_board(desk, a, now):
    if a.action == "map":
        for topic, (sender, receivers, use) in board.ROUTES.items():
            print(f"{sender:<10} -> {', '.join(receivers):<28} {topic:<13} {use}")
    elif a.action == "done":
        if not (a.id and a.outcome):
            raise DeskError("board done needs --id and --outcome")
        show(board.done(desk, now, a.id, a.outcome))
    elif a.action == "log":
        for m in board.messages(desk).values():
            print(board.line(m) + (f"  => {m['done']['outcome']}" if m["done"] else ""))
    else:
        todo = relay.waiting(desk, now)
        print("\n".join(board.line(m) for m in todo) or "Nothing is waiting.")


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--home", help="desk folder (default: $TRADING_DESK_HOME or ./desk)")
    common.add_argument("--now", help="act as of this ISO time with offset, e.g. to log a past fill")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, text):
        s = sub.add_parser(name, help=text, parents=[common])
        s.set_defaults(fn=fn)
        return s

    add("fetch", cmd_fetch, "get daily history and quotes for the watchlist")
    add("cycle", cmd_cycle, "fetch, then run every agent that needs no research, in order")
    s = add("board", cmd_board, "messages between the agents")
    s.add_argument("action", nargs="?", default="waiting", choices=["waiting", "log", "map", "done"])
    s.add_argument("--id")
    s.add_argument("--outcome")
    add("init", cmd_init, "create the desk folder and your rules file").add_argument("--equity", type=float)
    add("plan", cmd_plan, "run the 12 checks on a plan (agent 1)").add_argument("file")
    s = add("alert", cmd_alert, "price and time alerts (agent 2)")
    s.add_argument("action", choices=["add", "from-plan", "check", "list", "cancel", "pine"])
    s.add_argument("--kind", choices=alerts.KINDS)
    for f in ("--symbol", "--at", "--expires", "--label", "--plan", "--quotes", "--id"):
        s.add_argument(f)
    s.add_argument("--value", type=float)
    s = add("replay", cmd_replay, "test a setup on past days (agent 3)")
    s.add_argument("--bars", help="price CSV (default: what `fetch` saved)")
    s.add_argument("--plan")
    s.add_argument("--symbol")
    s.add_argument("--direction", default="long", choices=["long", "short"])
    s.add_argument("--setup", choices=list(replay.SETUPS))
    for f in ("--lookback", "--down-bars", "--max-bars"):
        s.add_argument(f, type=int)
    for f in ("--stop-pct", "--target-pct"):
        s.add_argument(f, type=float)
    s = add("calendar", cmd_calendar, "the week's events (agent 4)")
    s.add_argument("action", choices=["set", "week"])
    s.add_argument("file", nargs="?")
    s.add_argument("--days", type=int, default=7, help="look further than a week")
    s = add("movers", cmd_movers, "biggest daily moves (agent 5)")
    s.add_argument("--bars", help="price CSV (default: what `fetch` saved)")
    s.add_argument("--symbol")
    s.add_argument("--top", type=int, default=5)
    s.add_argument("--last", type=int, help="only the last N days")
    s.add_argument("--causes", metavar="FILE", help="post researched causes to the other agents")
    add("brief", cmd_brief, "desk status for the morning note (agent 6)")
    add("note", cmd_note, "send the finished morning note to the planner (agent 6)").add_argument("file")
    s = add("scan", cmd_scan, "rank pre-market gaps (agent 7)")
    s.add_argument("--quotes", help="quotes JSON (default: what `fetch` saved)")
    s.add_argument("--bars", action="append", metavar="SYMBOL=CSV")
    add("stats", cmd_stats, "analytics from the journal (agent 8)")
    add("flow", cmd_flow, "age and match big-money filings (agent 9)").add_argument("file")
    s = add("journal", cmd_journal, "record trades (agent 10)")
    s.add_argument("action", choices=["open", "close", "list"])
    s.add_argument("--price", type=float)
    s.add_argument("--shares", type=float)
    s.add_argument("--stop", type=float)
    s.add_argument("--fees", type=float)
    s.add_argument("--direction", choices=["long", "short"])
    s.add_argument("--reason", choices=book.EXIT_REASONS)
    for f in ("--plan", "--symbol", "--id"):
        s.add_argument(f)
    for f in ("--emotion", "--worked", "--repeat", "--ideas", "--chart"):
        s.add_argument(f, default="")
    return p


def main(argv=None) -> int:
    a = parser().parse_args(argv)
    try:
        desk, now = Desk(a.home), now_ny(a.now)
        code = a.fn(desk, a, now) or 0
        for m in relay.react(desk, now):
            print(f"{board.line(m)}  => {m['done']['outcome']}", file=sys.stderr)
            if m["done"]["outcome"].startswith("FAILED"):
                code = 2
        return code
    except DeskError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
