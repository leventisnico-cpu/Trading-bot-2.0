"""Is the ten-agent team ready for a funded account? Checks boss/RULES.md. Reads records, changes nothing.

By hand: the fills on TradingView against the ledger (second half of point 5), and the firm (point 6).

python3 boss/review.py /mnt/project-files/
"""

import csv
import json
import random
import sys
from pathlib import Path

START = 1e5
CHECKPOINTS = (100, 200, 300, 400)      # closed trades of one version of the rules
BARS = (2.4, 2.8, 3.2)                  # t needed by the first, second, and every later version
DROP_T = -1.5                           # at the first checkpoint; later ones drop any average of zero or less
MIN_DAYS = 20
MIN_PLACED = 50                         # trades really sent to TradingView in time
MIN_CHANCE = 0.70                       # of passing the firm's test, from the team's own days
DAY_LOSS, TOTAL_LOSS, TARGETS = 5.0, 10.0, (10.0, 5.0)   # the firm's limits in %, to be confirmed with the firm


def read(path):
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def t_stat(x):
    n = len(x)
    if n < 2:
        return 0.0
    mean = sum(x) / n
    var = sum((v - mean) ** 2 for v in x) / (n - 1)
    return mean / (var / n) ** 0.5 if var else 0.0


def by_day(trades, value):
    """Totals by closing day: trades on one day move together, so days are the honest unit."""
    out = {}
    for t in trades:
        day = t["closed_utc"][:10]
        out[day] = out.get(day, 0.0) + value(t)
    return list(out.values())


def r(trade):
    return float(trade["pnl_usd"]) / float(trade["risk_usd"])


def judge(trades, version):
    """The verdict of the checkpoints reached so far, each looked at once, in order."""
    bar = BARS[min(version, len(BARS)) - 1]
    for n in CHECKPOINTS:
        if len(trades) < n:
            return "KEEP TRADING", "%d of %d trades to the next checkpoint" % (len(trades), n)
        part = trades[:n]
        t, mean = t_stat(by_day(part, r)), sum(map(r, part)) / n
        if t >= bar:
            return "PASSED", "at %d trades: %+.2fR a trade, t %.1f, needed %.1f" % (n, mean, t, bar)
        if t <= DROP_T if n == CHECKPOINTS[0] else mean <= 0:
            return "DROP", "at %d trades: %+.2fR a trade, t %.1f" % (n, mean, t)
    return "DROP", "no pass in %d trades" % n


def chance(days_pct, runs=4000, longest=400, seed=1):
    """Share of runs that reach both targets without breaking a limit, drawing the team's own days at random."""
    rng, won = random.Random(seed), 0
    for _ in range(runs):
        for target in TARGETS:
            total = 0.0
            for _ in range(longest):
                day = rng.choice(days_pct)
                total += day
                if day <= -DAY_LOSS or total <= -TOTAL_LOSS or total >= target:
                    break
            if day <= -DAY_LOSS or total < target:
                break
        else:
            won += 1
    return won / runs


def review(trades):
    if not trades:
        return {"verdict": "NO DAY TRADES YET"}
    trades = sorted(trades, key=lambda t: t["closed_utc"])
    version = max(int(t["rules"]) for t in trades)
    mine = [t for t in trades if int(t["rules"]) == version]
    verdict, why = judge(mine, version)
    daily = [100 * d / START for d in by_day(mine, lambda t: float(t["pnl_usd"]))]
    total = low = 0.0
    for t in mine:
        total += 100 * float(t["pnl_usd"]) / START
        low = min(low, total)
    placed = [t for t in mine if t["on_tradingview"] == "yes"]
    points = {
        "1 makes money": verdict == "PASSED",
        "2 at least %d days" % MIN_DAYS: len(daily) >= MIN_DAYS,
        "3 inside the firm's limits": min(daily) > -DAY_LOSS and low > -TOTAL_LOSS,
        "4 likely to pass the firm's test": len(daily) >= MIN_DAYS and chance(daily) >= MIN_CHANCE,
        "5 enough trades really placed": len(placed) >= MIN_PLACED,
    }
    return {"rules": version, "trades": len(mine), "days": len(daily), "average_r": round(sum(map(r, mine)) / len(mine), 3),
            "result_pct": round(total, 2), "worst_below_start_pct": round(low, 2), "verdict": verdict, "why": why,
            "points": points, "placed_on_tradingview": len(placed)}


def main(root):
    print(json.dumps(review(read(Path(root) / "team/daytrades.csv")), indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
