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

from trading_desk import alerts, book, market, planner, replay  # noqa: E402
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
    res = planner.save_plan(desk, plan, now, acct, replay.evidence_for(desk, plan, now))
    print(f"{res['id']}: {res['verdict']}")
    for c in res["checks"]:
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {c['check']}: {c['detail']}")
    print(f"  Evidence  {res['evidence']}")
    return 0 if res["verdict"] == "PAPER-GO" else 1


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
        show(alerts.check(desk, load_json(a.quotes) if a.quotes else {}, now))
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
    bars = load_bars(a.bars, kw["symbol"])
    if a.plan and bars.intraday:
        raise DeskError("a plan's time limit is in days: replay it on daily bars, "
                        "or give explicit parameters with --max-bars for intraday bars")
    show(replay.run_logged(desk, bars, now, **kw))


def cmd_calendar(desk, a, now):
    if a.action == "set":
        if not a.file:
            raise DeskError("calendar set needs a file")
        cal = planner.save_calendar(desk, a.file)
        show(f"Saved {len(cal['events'])} events, verified {cal['verified_from']} to {cal['verified_through']}.")
        return
    cal, end = planner.load_calendar(desk), now + timedelta(days=a.days)
    if cal:
        for e in planner.events_between(cal, now, end):
            print(f"{parse_ts(e['timestamp']):%a %b %d %H:%M ET}  {e['impact']:<6}  {e['name']}  ({e['source']})")
    if not planner.covers(cal, now, end):
        print(f"INCOMPLETE: no verified calendar covers all of the next {a.days} days. Unknown is not quiet.")


def cmd_movers(desk, a, now):
    show(market.movers(load_bars(a.bars, a.symbol), top=a.top, last=a.last))


def cmd_scan(desk, a, now):
    history = {}
    for item in a.bars or []:
        sym, _, path = item.partition("=")
        if not path:
            raise DeskError("--bars takes SYMBOL=file.csv")
        history[sym.upper()] = load_bars(path, sym)
    show(market.scan(load_json(a.quotes), desk.rules()["universe"]["symbols"], now, history))


def cmd_flow(desk, a, now):
    show(market.big_money(load_json(a.file), desk.rules()["universe"]["symbols"], now.date()))


def cmd_journal(desk, a, now):
    if a.action == "open":
        rec = book.open_trade(desk, now=now, price=a.price, shares=a.shares, plan_id=a.plan, symbol=a.symbol,
                              direction=a.direction, stop=a.stop, emotion=a.emotion)
    elif a.action == "close":
        rec = book.close_trade(desk, a.id, now=now, price=a.price, reason=a.reason, fees=a.fees,
                               emotion=a.emotion, worked=a.worked, repeat=a.repeat, ideas=a.ideas, chart=a.chart)
    else:
        rec = list(book.trades(desk).values())
    show(rec)


def cmd_stats(desk, a, now):
    show(book.analytics(desk))


def cmd_brief(desk, a, now):
    """The numbers half of the morning note."""
    rules = desk.rules()
    acct, r, cal = book.account(desk, rules, now), rules["risk"], planner.load_calendar(desk)
    end = now + timedelta(days=1)
    show({
        "as_of": now.isoformat(), "equity": round(acct["equity"], 2), "drawdown_pct": round(acct["drawdown_pct"], 2),
        "pnl_today": round(acct["pnl_today"], 2),
        "trades_left_today": max(0, int(r["max_trades_per_day"]) - acct["trades_today"]),
        "open_trades": [{k: t[k] for k in ("id", "symbol", "direction", "price", "stop", "target", "exit_by")}
                        for t in acct["open"]],
        "active_alerts": [x["label"] for x in alerts.active(desk).values()],
        "calendar_verified_next_24h": planner.covers(cal, now, end),
        "events_next_24h": planner.events_between(cal, now, end) if cal else [],
    })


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

    add("init", cmd_init, "create the desk folder and your rules file").add_argument("--equity", type=float)
    add("plan", cmd_plan, "run the 12 checks on a plan (agent 1)").add_argument("file")
    s = add("alert", cmd_alert, "price and time alerts (agent 2)")
    s.add_argument("action", choices=["add", "from-plan", "check", "list", "cancel", "pine"])
    s.add_argument("--kind", choices=alerts.KINDS)
    for f in ("--symbol", "--at", "--expires", "--label", "--plan", "--quotes", "--id"):
        s.add_argument(f)
    s.add_argument("--value", type=float)
    s = add("replay", cmd_replay, "test a setup on past days (agent 3)")
    s.add_argument("--bars", required=True)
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
    s.add_argument("--bars", required=True)
    s.add_argument("--symbol")
    s.add_argument("--top", type=int, default=5)
    s.add_argument("--last", type=int, help="only the last N days")
    add("brief", cmd_brief, "desk status for the morning note (agent 6)")
    s = add("scan", cmd_scan, "rank pre-market gaps (agent 7)")
    s.add_argument("--quotes", required=True)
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
        return a.fn(Desk(a.home), a, now_ny(a.now)) or 0
    except DeskError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
