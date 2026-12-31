"""Would steady-risk sizing have been better than the same size every day? Usage: python3 quant_desk/size_check.py /mnt/project-files/

Written down before the first run: the 681 past big-size trades (2020 to 2026, used prices), entries and exits untouched.
Only the size changes: 1.9 x (average forecast of the last 252 days / forecast for the day), at most 2.0 times the account.
One comparison, no other setting tried. Judged on the worst fall and the average result per dollar at risk, not on the total.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import report
from quant_desk import formulas as f

if __name__ == "__main__":
    big, _ = report.past(Path(sys.argv[1]) / "quant-research" / "replay-2020-2026")
    d = report.daily()
    sd = pd.Series(report.forecasts(d)[:len(d)], d.index)
    usual = sd.rolling(252).mean().shift()
    times = pd.Series({t: f.steady_size(report.SIZE, usual[t], sd[t], report.MOST) for t in big["day"].unique()})
    for name, part in (("2020-2023", big[big["day"] < "2024"]), ("2024-2026", big[big["day"] >= "2024"]), ("all", big)):
        n = int(((d.index >= part["day"].min()) & (d.index <= part["day"].max())).sum())
        less = part["day"].map(times)                               # third row, added after the first run: is it the timing, or just being smaller?
        for kind, size in (("same, smaller", pd.Series(less.mean(), part.index)), ("same size", pd.Series(report.SIZE, part.index)), ("steady risk", part["day"].map(times))):
            usd = part["ret"] * size * report.ACCOUNT
            by = usd.groupby(part["day"]).sum()
            total = usd.cumsum()
            fall = (total.cummax().clip(lower=0) - total).max()
            quiet = np.concatenate([by / report.ACCOUNT, np.zeros(n - len(by))])
            print(f"{name} {kind:13s} average size {size.mean():.2f}  trade {usd.mean():+6.0f}  sd {usd.std():5.0f}  per sd {usd.mean() / usd.std():+.3f}  total {usd.sum():+8.0f}  worst fall {fall:6.0f}"
                  f"  worst day {by.min():+7.0f}  attempt fails in a year {100 * f.ruin(quiet, 1, 252, report.FAIL)[0]:.0f}%")
