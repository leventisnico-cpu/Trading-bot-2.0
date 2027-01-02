"""SPY from the open to the close on what other markets did overnight. Rules: RULES.md.

python3 -m research.entry_signal.spy_run STOCK_FOLDER FUND_FOLDER FIRST LAST
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from research.entry_signal.run import tstat
from research.stock_day.run import load, returns

COST = 1.2


def surprise(other: pd.Series, spy: pd.Series, back: int = 252) -> pd.Series:
    """The other market's overnight move beyond what SPY's gap explains, in usual sizes, from earlier days only."""
    x = pd.DataFrame({"o": other, "s": spy})
    beta = (x["o"].rolling(back).cov(x["s"]) / x["s"].rolling(back).var()).shift()
    base = (x["o"].rolling(back).mean() - beta * x["s"].rolling(back).mean()).shift()
    left = x["o"] - beta * x["s"] - base
    return left / left.rolling(back, min_periods=120).std().shift()


def sides(stocks: str, funds: str) -> tuple[pd.DataFrame, pd.Series]:
    px, fx = load(stocks), load(funds)
    _, night, ok = returns(px)
    o, c = px["open"]["SPY"], px["close"]["SPY"]
    gap = o / c.shift() - 1
    fo, fc = (fx[k].reindex(o.index) for k in ("open", "close"))
    fund = fo / fc.shift() - 1
    z = pd.DataFrame(
        {
            "A volatility": -surprise(fund["VIXY"], gap),
            "B bonds": surprise(fund["HYG"], gap),
            "C stocks": surprise(night.where(ok).mean(axis=1), gap),
        }
    )
    out = np.sign(z).where(z.abs() >= 1, 0.0)
    dates = pd.to_datetime(
        (Path(__file__).parent / "jobs_cpi_dates.txt").read_text().split()
    )
    usual = (c / c.shift() - 1).rolling(14).std().shift()
    news = pd.Series(o.index.isin(dates), o.index) & (gap.abs() >= 0.5 * usual)
    out["D news gap"] = np.sign(gap).where(news, 0.0)
    return out, c / o - 1


if __name__ == "__main__":
    side, day = sides(sys.argv[1], sys.argv[2])
    side, day = side.loc[sys.argv[3] : sys.argv[4]], day.loc[sys.argv[3] : sys.argv[4]]
    for name, s in side.items():
        r = (s * day - s.abs() * COST / 1e4)[s != 0].dropna()
        years = r.groupby(r.index.year).sum()
        print(
            f"{name:13} {len(r):5} trades, {r.mean() * 1e4:+5.1f} bp each after costs, t {tstat(r):+.2f}, years up {(years > 0).sum()}/{len(years)}"
        )
