"""Practice account for the credit warning. No broker, no real money.

python3 boss/credit_book.py STATE_DIR

Rules: idea B in research/lessons/RULES.md. Works like research/new_markets/book.py: the account is
worked out again from START each time, and nothing is added if recorded days no longer match.
"""

import datetime as dt
import importlib.util
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1] / "research"
sys.path.insert(0, str(ROOT / "new_markets"))
import book  # noqa: E402

spec = importlib.util.spec_from_file_location("lessons", ROOT / "lessons" / "run.py")
lessons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lessons)

START = "2026-12-30"      # first day that can trade, on the signal from the close before
FIELDS = ["day", "equity", "always_long_equity", "spy_pct", "fall_from_peak_pct"]
LINE = "{day}: ${equity}, always long ${always_long_equity}, SPY {spy_pct}%, fall {fall_from_peak_pct}%, "


def last_close(now):
    """The newest date whose session is over, given the time in New York."""
    return str((now if now.hour >= 17 else now - dt.timedelta(days=1)).date())


def rows(px, goal, always, funds_until):
    """Finished days since START whose signal, from the close before, is complete.

    Fund prices come out hours after the stock close, so the newest signal can be missing."""
    known = px.index[px.index > funds_until]
    if len(known) > 1:
        px = px[:known[0]]
    if px.index[-1] < pd.Timestamp(START):
        return []
    first = px.index.get_loc(px.index[px.index >= START][0]) - 1
    px, goal, always = px.iloc[first:], goal.reindex(px.index).iloc[first:], always.reindex(px.index).iloc[first:]
    r, w = lessons.simulate(px, goal, lessons.COST)
    passive, _ = lessons.simulate(px, always, lessons.COST)
    equity, held = book.EQUITY * (1 + r).cumprod(), book.EQUITY * (1 + passive).cumprod()
    peak = equity.cummax()
    return [{"day": str(d.date()), "equity": round(equity[d], 2), "always_long_equity": round(held[d], 2),
             "spy_pct": round(100 * w.SPY[d], 2), "fall_from_peak_pct": round(100 * (1 - equity[d] / peak[d]), 2)}
            for d in px.index[1:]]


def main(folder):
    end = last_close(dt.datetime.now(ZoneInfo("America/New_York")))
    px, goal, always = lessons.credit(end)
    funds_until = min(lessons.prices(s, end).index[-1] for s in ("VWEHX", "VFITX"))
    print("credit", book.update(folder, rows(px, goal, always, funds_until), FIELDS, LINE))


if __name__ == "__main__":
    main(sys.argv[1])
