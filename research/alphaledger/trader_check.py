"""Is a trader's record what its monthly calendar suggests?  python3 -m research.alphaledger.trader_check

The site's calendar counts closed trades only, so a trader who keeps losers open shows green months.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path


def flags(t: dict[str, str]) -> list[str]:
    fall, worst = -float(t["max_fall_pct"]), max(-float(t["worst_month_pct"]), 0.0)
    out = []
    if fall > 8 and fall > 2.5 * worst + 5:
        out.append(f"calendar hides losses: fell {fall:.0f}%, worst month shown {float(t['worst_month_pct']):+.1f}%")
    if float(t["equity_pct_of_balance"]) < 95:
        out.append(f"open losses now: {100 - float(t['equity_pct_of_balance']):.0f}% of the balance")
    if "layering" in t["style"] or "losers" in t["style"]:
        out.append("adds to or holds losing trades")
    if fall > 8:
        out.append("fell more than the 8% a funded account allows")
    if int(t["months"]) < 24:
        out.append(f"short record: {t['months']} months")
    return out


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("leaders.csv")
    for row in csv.DictReader(path.open()):
        print(f"{row['name']}: " + ("; ".join(flags(row)) or "no warning"))
