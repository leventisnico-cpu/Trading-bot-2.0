"""Practice account for idea B, crypto trend. No broker, no real money.

python3 research/new_markets/book.py STATE_DIR

Adds every finished UTC day since START to STATE_DIR/days.csv. The whole account is worked out
again from START each time, and nothing is added if the days already recorded no longer match.
"""

import csv
import datetime as dt
import sys
from pathlib import Path

import pandas as pd

import run

START = "2026-12-30"      # first day that can trade, on the signal from the close before
EQUITY = 100_000.0
STOP_AT = 0.10            # the fall allowed by every stage in RULES.md
FIELDS = ["day", "equity", "always_long_equity", "btc_pct", "eth_pct", "fall_from_peak_pct"]
LINE = "{day}: ${equity}, always long ${always_long_equity}, BTC {btc_pct}%, ETH {eth_pct}%, fall {fall_from_peak_pct}%, "


def account(px, targets, cost=0.002):
    """Equity and holdings by day, starting in cash the day before START."""
    first = px.index.get_loc(pd.Timestamp(START)) - 1
    r, w = run.simulate(px.iloc[first:], targets.iloc[first:], cost)
    return (EQUITY * (1 + r).cumprod())[START:], w[START:]


def rows(px, signal, base):
    equity, w = account(px, signal * base)
    passive, _ = account(px, base)
    peak = equity.cummax().clip(lower=EQUITY)
    return [{"day": str(d.date()), "equity": round(equity[d], 2), "always_long_equity": round(passive[d], 2),
             "btc_pct": round(100 * w["BTC-USD"][d], 2), "eth_pct": round(100 * w["ETH-USD"][d], 2),
             "fall_from_peak_pct": round(100 * (1 - equity[d] / peak[d]), 2)} for d in equity.index]


def update(folder, fresh, fields=FIELDS, line=LINE):
    """Append the new rows. Returns a one-line report."""
    path = Path(folder) / "days.csv"
    old = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    if len(old) > len(fresh):
        return "STOPPED: fewer days of prices than days recorded"
    for a, b in zip(old, fresh):
        if a["day"] != b["day"] or abs(float(a["equity"]) - b["equity"]) > 0.0005 * EQUITY:
            return "STOPPED: %s no longer matches the prices (%s recorded, %s now)" % (a["day"], a["equity"], b["equity"])
    if old and float(old[-1]["fall_from_peak_pct"]) >= 100 * STOP_AT:
        return "STOPPED: down %s%% on %s, the limit is 10%%" % (old[-1]["fall_from_peak_pct"], old[-1]["day"])
    new = fresh[len(old):]
    for i, row in enumerate(new):
        if row["fall_from_peak_pct"] >= 100 * STOP_AT:
            new = new[:i + 1]
            break
    if not old and not new:
        return "no finished day yet"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fields)
        if not old:
            w.writeheader()
        w.writerows(new)
    last = new[-1] if new else old[-1]
    return line.format(**last) + "%d days" % (len(old) + len(new))


def main(folder):
    yesterday = str((dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).date())
    px, signal, base = run.crypto(yesterday)
    fresh = rows(px, signal, base) if px.index[-1] >= pd.Timestamp(START) else []
    print("crypto", update(folder, fresh))


if __name__ == "__main__":
    main(sys.argv[1])
