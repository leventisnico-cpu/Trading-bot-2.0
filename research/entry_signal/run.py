"""Sharper gap fades on many stocks. Rules: RULES.md.

python3 -m research.entry_signal.run STOCK_FOLDER FUND_FOLDER FIRST LAST
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from research.stock_day.run import big_gaps, load, returns

FUNDS = [
    "XLK",
    "XLF",
    "XLV",
    "XLY",
    "XLP",
    "XLE",
    "XLI",
    "XLB",
    "XLU",
    "XLRE",
    "XLC",
    "SMH",
    "IGV",
    "XBI",
    "KRE",
    "XHB",
    "ITB",
    "XRT",
    "XOP",
    "GDX",
    "IYT",
    "ITA",
    "IYZ",
    "KIE",
    "IHI",
]
EACH, TOTAL, BACK = 0.05, 1.0, 126


def slope(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Slope of each column of y on x, days with a missing y left out."""
    seen = ~np.isnan(y)
    x2 = np.where(seen, x[:, None], np.nan)
    x2 = x2 - np.nanmean(x2, axis=0)
    y2 = y - np.nanmean(y, axis=0)
    return np.nansum(x2 * y2, axis=0) / np.nansum(x2**2, axis=0)


def left_over(night: pd.DataFrame, spy: pd.Series, funds: pd.DataFrame) -> pd.DataFrame:
    """Today's gap after SPY and the closest industry fund, using loadings from earlier days only."""
    n, s, f = night.to_numpy(), spy.to_numpy(), funds.to_numpy()
    out = np.full(n.shape, np.nan)
    for t in range(BACK, len(n)):
        w = slice(t - BACK, t)
        past_s = np.nan_to_num(s[w])
        use = np.flatnonzero((~np.isnan(n[w])).sum(axis=0) >= 100)
        ok = np.flatnonzero((~np.isnan(f[w])).all(axis=0) & ~np.isnan(f[t]))
        if not len(use) or not len(ok) or np.isnan(s[t]):
            continue
        y, x = n[w][:, use], f[w][:, ok]
        by, bx = slope(y, past_s), slope(x, past_s)
        ry = y - past_s[:, None] * by
        ry = np.nan_to_num(ry - np.nanmean(ry, axis=0))
        rx = x - past_s[:, None] * bx
        rx = rx - rx.mean(axis=0)
        corr = (ry.T @ rx) / np.sqrt((ry**2).sum(0)[:, None] * (rx**2).sum(0)[None, :])
        best = np.nan_to_num(corr, nan=-1).argmax(axis=1)
        load_f = (ry * rx[:, best]).sum(0) / (rx[:, best] ** 2).sum(0)
        out[t, use] = (
            n[t, use] - by * s[t] - load_f * (f[t, ok][best] - bx[best] * s[t])
        )
    return pd.DataFrame(out, night.index, night.columns)


def fade(gap: pd.DataFrame, ok: pd.DataFrame, size: float = 2.0) -> pd.DataFrame:
    z = gap / gap.rolling(63, min_periods=50).std().shift()
    return (-np.sign(z)).where((z.abs() >= size) & ok, 0.0)


def account(
    side: pd.DataFrame, day: pd.DataFrame, spy_day: pd.Series, cost: float
) -> pd.Series:
    n = side.abs().sum(axis=1)
    w = np.minimum(EACH, TOTAL / n.where(n > 0)).fillna(0.0)
    net = side.sum(axis=1) * w
    return (
        (side * day).sum(axis=1) * w
        - net * spy_day.fillna(0)
        - n * w * cost / 1e4
        - net.abs() / 1e4
    )


def tstat(r: pd.Series) -> float:
    return float(r.mean() / r.std() * len(r) ** 0.5)


def signals(
    stocks: str, funds: str
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, pd.Series]:
    px, fx = load(stocks), load(funds)
    day, night, ok = returns(px)
    ok = ok & day.notna()
    spy_night = px["open"]["SPY"] / px["close"]["SPY"].shift() - 1
    # The VIX file has rows on market holidays; drop them before looking at yesterday's close.
    fo, fc = (fx[k].reindex(day.index)[FUNDS] for k in ("open", "close"))
    fund_night = fo / fc.shift() - 1
    wild = fx["close"]["^VIX"].dropna().reindex(day.index, method="ffill").shift() >= 20
    x = big_gaps(px)[0]
    i = fade(left_over(night, spy_night, fund_night), ok)
    side = {"X": x, "V": x.mul(wild, axis=0), "I": i, "VI": i.mul(wild, axis=0)}
    return side, day, px["close"]["SPY"] / px["open"]["SPY"] - 1


def report(
    side: dict[str, pd.DataFrame],
    day: pd.DataFrame,
    spy: pd.Series,
    first: str,
    last: str,
) -> None:
    for name, s in side.items():
        s, d, m = s.loc[first:last], day.loc[first:last], spy.loc[first:last]
        ex = (s * d.sub(m, axis=0)).where(s != 0)
        parts = []
        for v in (1, -1):
            p = ex.where(s == v)
            parts.append(
                f"{np.nanmean(p.to_numpy()) * 1e4:+.1f} (t {tstat(p.mean(axis=1).dropna()):+.1f})"
            )
        out = f"{name:3} {int(ex.count().sum()):6} trades, {np.nanmean(ex.to_numpy()) * 1e4:+5.1f} bp each; buys {parts[0]}, shorts {parts[1]}"
        for cost in (5.0, 10.0):
            r = account(s, d, m, cost)
            eq = (1 + r).cumprod()
            years = r.groupby(r.index.year).sum()
            out += f" | {cost:.0f}bp: t {tstat(r):+.2f}, {r.mean() * 252:+.1%}/y, fall {(1 - eq / eq.cummax()).max():.0%}, up {(years > 0).sum()}/{len(years)}"
        print(out)


if __name__ == "__main__":
    a = sys.argv
    report(*signals(a[1], a[2]), a[3], a[4])
