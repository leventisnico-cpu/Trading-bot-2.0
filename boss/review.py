"""The boss's weekly check of every bot against boss/RULES.md. Reads records, changes nothing.

python3 boss/review.py /mnt/project-files/ [YYYY-MM-DD]
"""

import csv
import datetime as dt
import json
import sys
from pathlib import Path

FIRE_T = -2.5
MIN_DAYS, MIN_TRADES = 60, 40
DAY_LOSS, TOTAL_LOSS = 0.05, 0.10       # what a funded account allows
# name: (days file, account size, own loss limit, judged on, passed every past test, days a record may be old)
ACCOUNTS = {
    "Crypto trend": ("crypto-trend/days.csv", 1e5, 0.10, "2028-12-30", True, 5),
    "Trend and carry futures": ("quant-paper/days.csv", 1e6, 0.20, "2028-12-28", False, 10),
    "Credit warning": ("credit-warning/days.csv", 1e5, 0.10, "2028-12-30", False, 6),
    "Desk team": ("team/days.csv", 1e5, 0.10, "2028-12-30", False, 6),
}
TJR = "tjr-paper/log.csv"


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


def account(name, root, today):
    file, start, limit, judged, passed, stale = ACCOUNTS[name]
    days = read(root / file)
    if not days:
        return {"bot": name, "verdict": "NO RECORDS YET", "why": "first trading day is 2026-12-30"}
    equity = [start + float(d["profit"]) if "profit" in d else float(d["equity"]) for d in days]
    before = [start] + equity[:-1]
    r = [e / b - 1 for e, b in zip(equity, before)]
    peak, fall = start, 0.0
    for e in equity:
        peak = max(peak, e)
        # the futures rules measure falls against the starting account, the others against the peak
        fall = max(fall, (peak - e) / (start if "profit" in days[0] else peak))
    t = t_stat(r)
    out = {"bot": name, "last_day": days[-1]["day"], "days": len(days), "result_pct": round(100 * (equity[-1] / start - 1), 2),
           "worst_fall_pct": round(100 * fall, 2), "t": round(t, 2),
           "funded_account_survives": min(r) > -DAY_LOSS and min(equity) > start * (1 - TOTAL_LOSS)}
    if "always_long_equity" in days[0]:
        out["ahead_of_holding_pct"] = round(100 * (equity[-1] - float(days[-1]["always_long_equity"])) / start, 2)
    late = (today - dt.date.fromisoformat(days[-1]["day"])).days
    if fall >= limit:
        verdict, why = "FIRE", "reached its own loss limit"
    elif len(r) >= MIN_DAYS and t <= FIRE_T:
        verdict, why = "FIRE", "reliable live loser"
    elif late > stale:
        verdict, why = "CHECK", "no record for %d days, the bot may not be running" % late
    elif str(today) >= judged:
        verdict, why = "JUDGE NOW", "its own judging date has come"
    else:
        verdict, why = "KEEP", "%d of %d days before results can fire it" % (min(len(r), MIN_DAYS), MIN_DAYS)
    out.update(verdict=verdict, why=why, judged_on=judged, passed_past_tests=passed)
    return out


def tjr(root, today):
    log = read(root / TJR)
    r = [float(x["result_r"]) for x in log if x["result_r"]]
    out = {"bot": "TJR on TradingView", "last_day": log[-1]["date"] if log else None, "trades": len(r),
           "average_r": round(sum(r) / len(r), 2) if r else None, "t": round(t_stat(r), 2)}
    if len(r) >= MIN_TRADES and t_stat(r) <= FIRE_T:
        out.update(verdict="ASK NICO TO FIRE", why="reliable live loser")
    elif not log or (today - dt.date.fromisoformat(log[-1]["date"])).days > 5:
        out.update(verdict="CHECK", why="no log line for over 5 days")
    else:
        out.update(verdict="KEEP", why="%d of %d trades before results can fire it" % (min(len(r), MIN_TRADES), MIN_TRADES))
    return out


def main(root, today=None):
    root, today = Path(root), dt.date.fromisoformat(today) if today else dt.date.today()
    for row in [account(n, root, today) for n in ACCOUNTS] + [tjr(root, today)]:
        print(json.dumps(row))


if __name__ == "__main__":
    main(*sys.argv[1:])
