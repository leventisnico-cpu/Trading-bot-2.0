"""Names the kind of day at the open, before any trade. Rules in PLAYBOOK.md. Only a quiet day changes anything: no trades."""

import day
import pandas as pd

WILD, QUIET, GAP = 0.012, 0.006, 0.5                 # a normal day's move, and an opening gap counted in normal days
STAY_OUT = ("quiet",)
TYPES = ("news", "short", "wild", "gap", "quiet", "ordinary")


def name(date, unit, gap, reports=()):
    """The first that fits, in the order of TYPES. `gap` is the open against yesterday's close."""
    d = str(pd.Timestamp(date).date())
    if d in day.FED or d in reports:
        return "news"
    if pd.Timestamp(date) in day.EARLY:
        return "short"
    if not unit > 0:
        return "unknown"
    if unit >= WILD:
        return "wild"
    if abs(gap) >= GAP * unit:
        return "gap"
    return "quiet" if unit < QUIET else "ordinary"


def by_day(table, reports=()):
    """{date: type} from the breakaway's table: one row a day is enough, everything is known at the open."""
    first = table.groupby("date").first()
    return {d: name(d, x["unit"], x["open"] / x["before"] - 1, reports) for d, x in first.iterrows()}
