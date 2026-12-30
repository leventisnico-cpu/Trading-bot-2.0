"""Test from RULES.md. python3 -I research/quant_os/test.py QUANT_OS_CLONE PRICES_DIR [--second NAME]"""

import csv
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
clone, prices = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
sys.path.append(str(clone))
from agents import backtest as his  # noqa: E402
from data.bars import Bar  # noqa: E402
from strategies import LOOKBACK, all_strategies, check  # noqa: E402

COST = {"SPY": 0.0005, "BTC-USD": 0.002}
SPLIT = "2020-01-01"


def load(m):
    path = prices / f"{m}.csv"
    if not path.exists():
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{m}?period1=0&period2=1798588800&interval=1d"
        x = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
        x = x["chart"]["result"][0]
        q = x["indicators"]["quote"][0]
        rows = [[str(datetime.fromtimestamp(t, timezone.utc).date())] + [q[k][i] for k in ("open", "high", "low", "close", "volume")]
                for i, t in enumerate(x["timestamp"])]
        with path.open("w", newline="") as f:
            csv.writer(f).writerows([r for r in rows if None not in r])
    return [Bar(r[0], *map(float, r[1:])) for r in csv.reader(path.open())]


def trades(m, bars, strategy, first, end):
    """His own backtest loop, keeping also each trade's result beyond holding. Trades must open and close inside the part."""
    his.COST = COST[m]
    part = [b for b in bars if first <= b.date < end]
    drift = (part[-1].close / part[0].close) ** (1 / (len(part) - 1)) - 1
    out, i = [], 209
    while i < len(bars) - 1:
        plan = bars[i + 1].date >= first and check(strategy, bars[max(0, i + 1 - LOOKBACK):i + 1])
        got = plan and his.play(plan, bars[i + 1:i + 1 + plan.days])
        if not got:
            i += 1
            continue
        days, price, why, fill = got
        if why != "still open" and bars[i + days].date < end:
            r = his.in_r(plan, fill, price)
            out.append((bars[i + 1].date, r, r - drift * days * fill / (plan.entry - plan.stop)))
        i += days
    return out


def line(name, t):
    n = len(t)
    if n < 2:
        return f"{name:<26} {n} trades"
    mean = lambda x: sum(x) / len(x)
    r, e = [x[1] for x in t], [x[2] for x in t]
    tt = lambda x: mean(x) / (sum((v - mean(x)) ** 2 for v in x) / (n - 1)) ** 0.5 * n ** 0.5
    return f"{name:<26} {n:>4} trades, {mean([v > 0 for v in r]):.0%} won, {mean(r):+.3f}R (t {tt(r):+.2f}), beyond holding {mean(e):+.3f}R (t {tt(e):+.2f})"


def main():
    second = sys.argv[4:] if "--second" in sys.argv else None
    first, end = (SPLIT, "2026-12-30") if second else ("1900", SPLIT)
    bars, every = {m: load(m) for m in COST}, []
    for m, b in bars.items():
        print(m, b[0].date, b[-1].date, len(b))
    for name, s in all_strategies().items():
        if second and name not in second:
            continue
        both = []
        for m, b in bars.items():
            t = trades(m, b, s, first, end)
            print(line(f"  {name} {m}", t))
            both += t
        every += both
        print(line(name, both))
        print(line("  last three years", [x for x in both if x[0] >= str(int(end[:4]) - 3) + end[4:]]))
    print(line("all five together", every))
    print(line("  last three years", [x for x in every if x[0] >= str(int(end[:4]) - 3) + end[4:]]))


main()
