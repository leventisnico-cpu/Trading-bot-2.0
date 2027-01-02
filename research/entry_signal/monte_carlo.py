"""Monte Carlo of a signal's daily results after costs, days without trades included.

python3 -m research.entry_signal.monte_carlo STOCK_FOLDER FUND_FOLDER HOURLY_FOLDER
Draws runs of days (10 on average), so streaks survive. "No edge" is the same days with their average taken out.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from research.entry_signal.entry_check import at_times
from research.entry_signal.run import account, signals

RUNS, YEAR, LONG = 10_000, 252, 2520


def paths(
    r: np.ndarray, days: int, runs: int = RUNS, block: float = 10.0
) -> np.ndarray:
    """Running total of drawn days, as a share of the starting account."""
    rng = np.random.default_rng(1)
    at = rng.integers(len(r), size=runs)
    out = np.empty((runs, days), dtype=np.float32)
    for t in range(days):
        fresh = rng.random(runs) < 1 / block
        at = np.where(fresh, rng.integers(len(r), size=runs), (at + 1) % len(r))
        out[:, t] = r[at]
    return out.cumsum(axis=1)


def first(hit: np.ndarray) -> np.ndarray:
    return np.where(hit.any(axis=1), hit.argmax(axis=1), hit.shape[1])


def summary(r: pd.Series, block: float = 10.0) -> dict[str, float]:
    p = paths(r.to_numpy(), LONG, block=block)
    y = p[:, :YEAR]
    peak = np.maximum(np.maximum.accumulate(y, axis=1), 0)
    up, down = first(p >= 0.10), first(p <= -0.08)
    end = y[:, -1]
    return {
        "typical year %": np.median(end) * 100,
        "bad year % (1 in 20)": np.percentile(end, 5) * 100,
        "good year % (1 in 20)": np.percentile(end, 95) * 100,
        "losing year": (end < 0).mean(),
        "6% fall in a year": ((peak - y).max(axis=1) >= 0.06).mean(),
        "+10% before -8%": (up < down).mean(),
        "neither in 10 years": ((up == LONG) & (down == LONG)).mean(),
    }


if __name__ == "__main__":
    side, day, spy = signals(sys.argv[1], sys.argv[2])
    s = side["I"]
    got = {
        f"I at the open, {c:.0f} bp": account(s, day, spy, c).loc["2022":].dropna()
        for c in (5.0, 8.0, 10.0)
    }
    px = at_times(sys.argv[3], 60, [630, 930])
    move = px[930] / px[630] - 1
    m = move.pop("SPY")
    late = (
        s.reindex(index=move.index, columns=move.columns)
        .where(move.notna(), 0.0)
        .fillna(0.0)
    )
    got["I at 10:30, 5 bp, 730 days"] = account(late, move, m, 5.0).dropna()
    got["X (practice rule), open, 5 bp"] = (
        account(side["X"], day, spy, 5.0).loc["2022":].dropna()
    )
    base = got["I at the open, 5 bp"]
    rows = {k: summary(v) for k, v in got.items()}
    rows["I, 5 bp, single days"] = summary(base, block=1.0)
    rows["I, 5 bp, half size"] = summary(base / 2)
    rows["I with no edge"] = summary(base - base.mean())
    print(pd.DataFrame(rows).T.round(2).to_string())
