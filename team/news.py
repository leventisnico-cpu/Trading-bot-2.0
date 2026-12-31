"""The calendar agent's notebook, after the news agent in Jake Schincariol's quant-os (MIT). It can only prevent buys.

python3 team/news.py /mnt/project-files/team/ MARKET|ALL FROM TO "reason, with its source"     (times in UTC)

Lines are only ever added. A hold counts from the moment it was written, never earlier, and for at most 30 hours.
"""

import csv
import sys
from pathlib import Path

import pandas as pd

import team

LONGEST = pd.Timedelta(hours=30)
FIELDS = ["written_utc", "market", "from_utc", "to_utc", "reason"]


def utc(text):
    t = pd.Timestamp(text)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def write(folder, market, start, end, reason, now=None):
    now, start, end = now or pd.Timestamp.now("UTC"), utc(start), utc(end)
    if market not in team.MARKETS + ("ALL",):
        raise SystemExit("Market must be ALL or one of " + ", ".join(team.MARKETS))
    if not start < end <= start + LONGEST or end <= now or not reason.strip():
        raise SystemExit("A hold needs a reason, an end in the future and at most 30 hours")
    path = Path(folder) / "holds.csv"
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(FIELDS)
        w.writerow([now.isoformat(), market, start.isoformat(), end.isoformat(), reason])


def mark(folder, bars):
    """The prices with a column `hold`: no buy may be decided when this hour ends."""
    path, out = Path(folder) / "holds.csv", {}
    lines = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    for m, b in bars.items():
        end = team.bar_end(m, b.index)
        hold = pd.Series(False, b.index)
        for x in lines:
            if x["market"] in (m, "ALL"):
                hold |= (end >= max(utc(x["from_utc"]), utc(x["written_utc"]))) & (end < utc(x["to_utc"]))
        out[m] = b.assign(hold=hold)
    return out


if __name__ == "__main__":
    write(*sys.argv[1:6])
    print("hold written. Tell the TradingView thread: its strategy and alert do not read holds.csv")
