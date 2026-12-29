"""Replays from RULES.md. python3 team/replay.py BARS_DIR 2025|2026"""

import json
import sys
from pathlib import Path

import pandas as pd

import store
import team

SEATS = Path(__file__).parent / "seats.json"
YEAR = {"2025": ("2025-01-01", "2026-01-01"), "2026": ("2026-01-01", "2026-12-29")}


def cut(bars, end):
    return {m: b[b.index < pd.Timestamp(end, tz="UTC")] for m, b in bars.items()}


def main(folder, year):
    start, end = YEAR[year]
    bars, start = cut(store.load(folder), end), pd.Timestamp(start, tz="UTC")
    go = lambda seats, always=False: team.run(bars, seats, start, always)
    line = lambda name, x: print("%-28s %s fills %d" % (name, team.stats(x["daily"]), len(x["fills"])))
    hold = go(team.FULL, True)
    line("always holding", hold)
    if year == "2026":
        final = go(json.loads(SEATS.read_text()))
        line("rebuilt team", final)
        print("beyond holding, t", team.difference_t(final["daily"], hold["daily"]))
        print((100 * final["by_market"].sum()).round(2).to_dict())
        return
    full = go(team.FULL)
    line("first team", full)
    seats = dict(team.FULL)
    for a in team.AGENTS:
        without = go({**team.FULL, a: 0})
        gain = full["daily"].sum() - without["daily"].sum()
        print("%-12s adds %+.2f%% t %+.2f" % (a, 100 * gain, team.difference_t(full["daily"], without["daily"])), end="  ")
        if gain < 0:
            sub = go({**team.FULL, a: 2})
            better = sub["daily"].sum() - without["daily"].sum()
            seats[a] = 2 if better > 0 else 0
            print("FIRED, substitute adds %+.2f%%: %s" % (100 * better, "hired" if seats[a] else "seat empty"), end="")
        print()
    line("rebuilt team", go(seats))
    SEATS.write_text(json.dumps(seats, indent=1) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
