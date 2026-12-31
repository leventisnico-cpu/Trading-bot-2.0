"""A learned ranking of stocks, decided the evening before, in at the open and out at the close.
Rules: NEXT_RULES.md, part 4.

python3 -m research.entry_signal.evening STOCK_FOLDER FUND_FOLDER LAST_YEAR [MODEL ...]
MODEL trees:5 is part 5: only stocks whose expected gain is more than 5 bp.

Needs scikit-learn, which the trading code does not use.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from research.entry_signal.learned import MODELS
from research.entry_signal.run import account, tstat
from research.stock_day.run import load, returns


def inputs(
    px: dict[str, pd.DataFrame], vix: pd.Series
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, pd.DataFrame]:
    """Inputs known the evening before, the day's move, and which stocks may be traded."""
    day, night, ok = returns(px)
    usual = day.rolling(63, min_periods=50).std()
    d = day.sub(day.mean(axis=1), axis=0)
    n = night.sub(night.mean(axis=1), axis=0)
    h, lo, c, v = (px[k][day.columns] for k in ("high", "low", "close", "volume"))
    x = {"place": (c - lo) / (h - lo).where(h > lo)}
    x["volume"] = np.log(
        v.where(v > 0) / v.where(v > 0).rolling(20, min_periods=15).mean()
    )
    for k in (1, 5, 20, 60, 250):
        least = max(1, int(k * 0.8))
        x[f"day{k}"] = d.rolling(k, min_periods=least).mean() * k**0.5 / usual
        x[f"night{k}"] = n.rolling(k, min_periods=least).mean() * k**0.5 / usual
    x["usual"] = np.log(usual)
    x["vix"] = pd.DataFrame(
        np.repeat(np.log(vix.to_numpy())[:, None], day.shape[1], 1),
        day.index,
        day.columns,
    )
    x = {k: t.shift() for k, t in x.items()}
    # Five sessions before today is the same weekday, apart from holidays.
    x["weekday"] = sum(d.shift(5 * j).fillna(0.0) for j in range(1, 11)) / usual.shift()
    x = {k: t.replace([np.inf, -np.inf], np.nan) for k, t in x.items()}
    return x, day, ok


def rank(
    x: dict[str, pd.DataFrame],
    day: pd.DataFrame,
    ok: pd.DataFrame,
    model: str,
    last: int,
    worth: float = 0.0,
) -> pd.DataFrame:
    """Best and worst 25 each day or, with `worth`, every stock whose expected gain beats that many bp."""
    a = np.stack([t.to_numpy(dtype=np.float32) for t in x.values()], axis=2)
    usual = np.exp(x["usual"])
    y = (day.sub(day.mean(axis=1), axis=0) / usual).clip(-3, 3).to_numpy()
    may = ok.to_numpy() & ~np.isnan(x["usual"].to_numpy())
    year = np.asarray(day.index.year)
    side = np.zeros(y.shape)
    for now in range(2012, last + 1):
        old = np.flatnonzero((year >= 2006) & (year < now))
        new = np.flatnonzero(year == now)
        if not len(new):
            continue
        use = may[old] & ~np.isnan(y[old])
        p = MODELS[model](a[old][use], y[old][use], a[new][may[new]])
        full = np.full((len(new), y.shape[1]), np.nan)
        full[may[new]] = p
        for i, t in enumerate(new):
            seen = np.flatnonzero(~np.isnan(full[i]))
            if worth and len(seen) >= 200:
                gain = (full[i] - np.nanmean(full[i])) * usual.to_numpy()[t] * 1e4
                side[t] = np.where(np.abs(gain) > worth, np.sign(gain), 0.0)
            elif len(seen) >= 200:
                order = seen[np.argsort(full[i][seen], kind="stable")]
                side[t, order[:25]], side[t, order[-25:]] = -1, 1
    return pd.DataFrame(side, day.index, day.columns)


def main(stocks: str, funds: str, last: int, only: list[str]) -> None:
    px, fx = load(stocks), load(funds)
    px = {k: v.loc["2005" : str(last)] for k, v in px.items()}
    vix = fx["close"]["^VIX"].dropna().reindex(px["close"].index, method="ffill")
    x, day, ok = inputs(px, vix)
    spy = px["close"]["SPY"] / px["open"]["SPY"] - 1
    for model in only or list(MODELS):
        name, _, worth = model.partition(":")
        side = rank(x, day, ok, name, last, float(worth or 0))
        begin = "2020" if last > 2019 else "2012"
        s, d, m = (v.loc[begin:] for v in (side, day, spy))
        s = s.where(d.notna(), 0.0)
        ex = (s * d).where(s != 0)
        r5, r10 = account(s, d.fillna(0.0), m, 5.0), account(s, d.fillna(0.0), m, 10.0)
        years = r5.groupby(r5.index.year).sum()
        print(
            f"{model:7} {int(ex.count().sum())} trades, {np.nanmean(ex.to_numpy()) * 1e4:+.1f} bp before costs "
            f"(t {tstat(ex.mean(axis=1).dropna()):+.2f}); 5 bp: t {tstat(r5):+.2f}, {r5.mean() * 252:+.1%} a year; "
            f"10 bp: t {tstat(r10):+.2f}; "
            + " ".join(f"{y}:{v:+.0%}" for y, v in years.items())
        )


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4:])
