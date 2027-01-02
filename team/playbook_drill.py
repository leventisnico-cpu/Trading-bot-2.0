"""Drill on stored past days. python3 team/playbook_drill.py /mnt/project-files/team/ OUT.csv"""

import csv
import sys
from pathlib import Path

import breakaway
import day
import pandas as pd
import playbook


def drill(b):
    got = breakaway.run({"SPY": b}, {"SPY": b}, b.index[0], 100_000.0)
    table = breakaway.table(b)
    kinds, first, rows = playbook.by_day(table), table.groupby("date").first(), []
    for d, kind in kinds.items():
        if kind == "unknown" or not first.loc[d, "usual"] > 0:
            continue
        mine = [x for x in got["trades"] if day.clock("SPY", pd.DatetimeIndex([x["opened"]]))[0][0] == d]
        x = first.loc[d]
        rows.append({"day": str(d.date()), "day_type": kind, "normal_day_pct": round(100 * x["unit"], 2), "gap_pct": round(100 * (x["open"] / x["before"] - 1), 2),
                     "strategy": "stay out" if kind in playbook.STAY_OUT else "breakaway", "trades": len(mine), "sides": " ".join("long" if t["side"] > 0 else "short" for t in mine),
                     "r": round(sum(t["r"] for t in mine), 2), "after_costs_usd": round(sum(t["pnl"] for t in mine), 2)})
    return rows


if __name__ == "__main__":
    b = pd.read_csv(Path(sys.argv[1]) / "daybars" / "SPY-5m.csv", index_col=0)
    b.index = pd.to_datetime(b.index, utc=True)
    rows = drill(b.astype(float))
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    t = pd.DataFrame(rows)
    print(t.groupby("day_type").agg(days=("day", "size"), trades=("trades", "sum"), r=("r", "sum"), usd=("after_costs_usd", "sum")))
    print("all days", len(t), "trades", t["trades"].sum(), "usd", round(t["after_costs_usd"].sum()))
