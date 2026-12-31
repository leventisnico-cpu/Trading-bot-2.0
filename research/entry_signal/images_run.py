"""Pairs trading and statistical arbitrage as day trades. Rules: second half of RULES.md.

python3 -m research.entry_signal.images_run STOCK_FOLDER FUND_FOLDER FIRST LAST
Both use prices up to yesterday's close only, trade at the open and leave at the close.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from research.entry_signal.run import EACH, FUNDS, TOTAL, account, tstat
from research.stock_day.run import load, returns

YEAR, PAIRS, BACK = 252, 40, 60


def closest_pairs(
    prices: np.ndarray, count: int = PAIRS
) -> tuple[np.ndarray, np.ndarray]:
    """The pairs of columns with the smallest squared distance, each scaled to start at 1."""
    p = prices / prices[0]
    sq = (p**2).sum(axis=0)
    d = sq[:, None] + sq[None, :] - 2 * p.T @ p
    d[np.tril_indices(len(d))] = np.inf
    best = np.argpartition(d, count - 1, axis=None)[:count]
    return np.unravel_index(best, d.shape)


def pairs_side(close: pd.DataFrame, ok: pd.DataFrame) -> pd.DataFrame:
    """Sum of pair positions per stock and day, decided at yesterday's close."""
    c, may = close.to_numpy(), ok.to_numpy()
    month = close.index.to_period("M")
    out = np.zeros(c.shape)
    for t in range(YEAR, len(c)):
        if t == YEAR or month[t] != month[t - 1]:
            w = c[t - YEAR : t]
            use = np.flatnonzero(~np.isnan(w).any(axis=0) & may[t])
            a, b = closest_pairs(w[:, use], min(PAIRS, len(use) * (len(use) - 1) // 2))
            a, b = use[a], use[b]
            scaled = w / w[0]
            gap = scaled[:, a] - scaled[:, b]
            mean, sd, start = gap.mean(axis=0), gap.std(axis=0), w[0]
        now = c[t - 1, a] / start[a] - c[t - 1, b] / start[b]
        z = (now - mean) / sd
        both = may[t, a] & may[t, b]
        for k in np.flatnonzero(both & (np.abs(z) >= 2)):
            out[t, a[k]] -= np.sign(z[k])
            out[t, b[k]] += np.sign(z[k])
    return pd.DataFrame(out, close.index, close.columns)


def score_side(
    close: pd.DataFrame, funds: pd.DataFrame, ok: pd.DataFrame
) -> pd.DataFrame:
    """Avellaneda-Lee score from the 60 days up to yesterday."""
    r, f = close.pct_change().to_numpy(), funds.pct_change().to_numpy()
    may = ok.to_numpy()
    out = np.zeros(r.shape)
    for t in range(BACK + 1, len(r)):
        y, x = r[t - BACK : t], f[t - BACK : t]
        use = np.flatnonzero(~np.isnan(y).any(axis=0) & may[t])
        x = x[:, ~np.isnan(x).any(axis=0)]
        if not len(use) or not x.shape[1]:
            continue
        y = y[:, use] - y[:, use].mean(axis=0)
        x = x - x.mean(axis=0)
        corr = (y.T @ x) / np.sqrt((y**2).sum(0)[:, None] * (x**2).sum(0)[None, :])
        best = x[:, np.nan_to_num(corr, nan=-1).argmax(axis=1)]
        left = y - best * (y * best).sum(0) / (best**2).sum(0)
        level = left.cumsum(axis=0)
        # The leftovers sum to zero over the window, so the value is measured against the fitted mean.
        a, b = level[:-1], level[1:]
        am, bm = a.mean(axis=0), b.mean(axis=0)
        slope = ((a - am) * (b - bm)).sum(0) / ((a - am) ** 2).sum(0)
        m = (bm - slope * am) / (1 - slope)
        noise = (b - bm - slope * (a - am)).std(axis=0)
        sd = noise / np.sqrt(np.clip(1 - slope**2, 1e-9, None))
        s = (level[-1] - m) / sd
        quick = (slope > 0) & (slope < np.exp(-1 / 30))
        out[t, use] = np.where(quick & (np.abs(s) >= 1.25), -np.sign(s), 0.0)
    return pd.DataFrame(out, close.index, close.columns)


def pair_account(side: pd.DataFrame, day: pd.DataFrame, cost: float) -> pd.Series:
    n = side.abs().sum(axis=1)
    w = np.minimum(EACH, TOTAL / n.where(n > 0)).fillna(0.0)
    return (side * day).sum(axis=1) * w - n * w * cost / 1e4


if __name__ == "__main__":
    px, fx = load(sys.argv[1]), load(sys.argv[2])
    day, _, ok = returns(px)
    ok = ok & day.notna()
    close = px["close"].drop(columns="SPY")
    funds = fx["close"].reindex(day.index)[[*FUNDS, "SPY"]]
    spy = px["close"]["SPY"] / px["open"]["SPY"] - 1
    first, last = sys.argv[3:5]
    sides = {"P": pairs_side(close, ok), "S": score_side(close, funds, ok)}
    for name, side in sides.items():
        s, d, m = (v.loc[first:last] for v in (side, day.fillna(0.0), spy))
        out = f"{name} {int(s.abs().sum().sum())} positions, {(s * d.sub(m, axis=0)).sum().sum() / s.abs().sum().sum() * 1e4:+.1f} bp each before costs"
        for cost in (0.0, 5.0, 10.0):
            r = pair_account(s, d, cost) if name == "P" else account(s, d, m, cost)
            years = r.groupby(r.index.year).sum()
            out += f" | {cost:.0f} bp: t {tstat(r):+.2f}, {r.mean() * 252:+.1%}/y, up {(years > 0).sum()}/{len(years)}"
        print(out)
