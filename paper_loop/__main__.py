"""python -m paper_loop run | demo | status | kill | reset   (simulated money only)"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from trading_desk import book, planner
from trading_desk.common import Desk, DeskError, load_bars, now_ny

from .broker import SimBroker
from .config import DEFAULT, load_config
from .killswitch import KillSwitch
from .loop import PaperLoop, merge
from .strategy import load_strategy

EXAMPLES = Path(__file__).with_name("examples")
START_EQUITY = 25_000


def run(desk: Desk, bars: dict[str, str], config: str, calendar: str | None) -> dict:
    cfg = load_config(config)
    desk.init(START_EQUITY)
    if calendar:
        planner.save_calendar(desk, calendar)
    rules, series = desk.rules(), {}
    for symbol, path in bars.items():
        series[symbol] = load_bars(path, symbol)
        if series[symbol].close_only:
            raise DeskError(f"{path}: needs open, high, low and close")
    feed = merge({s: b.rows for s, b in series.items()}, cfg.bar_length)
    equity = book.account(desk, rules, feed[0][1].ts)["equity"]
    loop = PaperLoop(desk, cfg, load_strategy(cfg.strategy), SimBroker(equity, rules, cfg.bar_length))
    return loop.run(feed)


def timeline(desk: Desk) -> str:
    out = []
    for e in desk.read("events"):
        detail = ", ".join(f"{k} {v}" for k, v in e.items() if k not in ("ts", "event") and v not in ("", 0, 0.0))
        out.append(f"{e['ts'][:16].replace('T', ' ')}  {e['event']:<9} {detail}")
    return "\n".join(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="paper_loop", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("run", "demo", "status", "kill", "reset"):
        s = sub.add_parser(name)
        s.add_argument("--home", default="paper_desk", help="folder for the rules, journal and kill switch")
        if name == "run":
            s.add_argument("--bars", action="append", required=True, metavar="SYMBOL=CSV")
            s.add_argument("--calendar", help="verified news calendar (JSON); without one every trade is refused")
            s.add_argument("--config", default=str(DEFAULT))
        if name == "kill":
            s.add_argument("--reason", default="stopped by hand")
        if name == "reset":
            s.add_argument("--by", required=True, help="who is turning trading back on")
    a = p.parse_args(argv)
    desk = Desk(a.home)
    try:
        if a.cmd in ("run", "demo"):
            if a.cmd == "demo":
                bars = {"SPY": str(EXAMPLES / "synthetic_day.csv")}
                result = run(desk, bars, str(DEFAULT), str(EXAMPLES / "synthetic_calendar.json"))
            else:
                pairs = [b.partition("=") for b in a.bars]
                if not all(path for _, _, path in pairs):
                    raise DeskError("--bars takes SYMBOL=file.csv")
                result = run(desk, {s.upper(): path for s, _, path in pairs}, a.config, a.calendar)
            print(timeline(desk))
            print(json.dumps(result, indent=2))
        elif a.cmd == "status":
            acct = book.account(desk, desk.rules(), now_ny())
            print(json.dumps({"kill_switch": KillSwitch(desk).reason() or "off", "equity": round(acct["equity"], 2),
                              "drawdown_pct": round(acct["drawdown_pct"], 2), "open_trades": len(acct["open"])}, indent=2))
        elif a.cmd == "kill":
            desk.path().mkdir(parents=True, exist_ok=True)
            KillSwitch(desk).trip(a.reason, now_ny())
            print("Kill switch ON. A running loop cancels its orders and closes its trades on the next bar.")
        else:
            KillSwitch(desk).reset(a.by, now_ny())
            print("Kill switch off.")
    except DeskError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
