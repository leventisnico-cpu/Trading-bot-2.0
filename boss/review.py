"""The boss's weekly check of the ten-agent team against boss/RULES.md. Reads records, changes nothing.

python3 boss/review.py /mnt/project-files/ [YYYY-MM-DD]
"""

import csv
import datetime as dt
import json
import sys
from pathlib import Path

FIRE_T = -2.5
MIN_DAYS = 60
DAY_LOSS, TOTAL_LOSS = 0.05, 0.10       # what a funded account allows
# name: (days file, account size, own loss limit, judged on, passed every past test, days a record may be old)
ACCOUNTS = {
    "Desk team": ("team/days.csv", 1e5, 0.10, "2028-12-30", False, 6),
}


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
    equity = [float(d["equity"]) for d in days]
    before = [start] + equity[:-1]
    r = [e / b - 1 for e, b in zip(equity, before)]
    peak, fall = start, 0.0
    for e in equity:
        peak = max(peak, e)
        fall = max(fall, (peak - e) / peak)
    t = t_stat(r)
    out = {"bot": name, "last_day": days[-1]["day"], "days": len(days), "result_pct": round(100 * (equity[-1] / start - 1), 2),
           "worst_fall_pct": round(100 * fall, 2), "t": round(t, 2),
           "funded_account_survives": min(r) > -DAY_LOSS and min(equity) > start * (1 - TOTAL_LOSS),
           "ahead_of_holding_pct": round(100 * (equity[-1] - float(days[-1]["always_long_equity"])) / start, 2)}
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


def main(root, today=None):
    root, today = Path(root), dt.date.fromisoformat(today) if today else dt.date.today()
    for name in ACCOUNTS:
        print(json.dumps(account(name, root, today)))


if __name__ == "__main__":
    main(*sys.argv[1:])
