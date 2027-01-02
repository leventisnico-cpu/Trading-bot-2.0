"""Do the gap fades still earn when the entry is later than the open?

python3 -m research.entry_signal.entry_check STOCK_FOLDER FUND_FOLDER BAR_FOLDER MINUTES
MINUTES: length of a bar in BAR_FOLDER (5 or 60).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from research.entry_signal.run import account, signals, tstat


def at_times(folder: str, step: int, times: list[int]) -> dict[int, pd.DataFrame]:
    """Price at each time of day (minutes after midnight, New York). 570 is the first bar's opening price."""
    got: dict[int, dict[str, pd.Series]] = {t: {} for t in times}
    for f in sorted(Path(folder).glob("*.json")):
        try:
            r = json.loads(f.read_text())["chart"]["result"][0]
            q = r["indicators"]["quote"][0]
            idx = pd.DatetimeIndex(
                pd.to_datetime(r["timestamp"], unit="s", utc=True)
            ).tz_convert("America/New_York")
        except (KeyError, TypeError, ValueError):
            continue
        minute = np.asarray(idx.hour * 60 + idx.minute)
        days = idx.normalize().tz_localize(None)
        for t in times:
            pick = minute == (570 if t == 570 else t - step)
            s = pd.Series(
                np.asarray(q["open" if t == 570 else "close"], dtype=float)[pick],
                days[pick],
            )
            got[t][f.stem] = s[~s.index.duplicated()]
    return {t: pd.DataFrame(v).sort_index() for t, v in got.items()}


if __name__ == "__main__":
    side, _, _ = signals(sys.argv[1], sys.argv[2])
    step = int(sys.argv[4])
    times = [570, 575, 600, 660, 955] if step == 5 else [570, 630, 690, 930]
    px = at_times(sys.argv[3], step, times)
    last = times[-1]
    for name in ("X", "I", "VI"):
        for a, b in [(t, last) for t in times[:-1]] + [
            (times[1], t) for t in times[2:-1]
        ]:
            move = px[b] / px[a] - 1
            m = move.pop("SPY")
            s = (
                side[name]
                .reindex(index=move.index, columns=move.columns)
                .where(move.notna(), 0.0)
                .fillna(0.0)
            )
            ex = (s * move.sub(m, axis=0)).where(s != 0)
            r = account(s, move, m, 5.0)
            print(
                f"{name:2} {a // 60}:{a % 60:02d}-{b // 60}:{b % 60:02d} {len(r)} days {int(ex.count().sum())} trades {np.nanmean(ex.to_numpy()) * 1e4:+6.1f} bp each before costs; 5 bp: t {tstat(r):+.2f}, {r.sum():+.1%} in all"
            )
