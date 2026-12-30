"""Test of INDEX_RULES.md. Usage: python3 index_run.py NAME=CSV_FOLDER[,CSV_FOLDER] ... [final] (any bar size up to 30 minutes)"""
import sys
import numpy as np
import pandas as pd
from run import grid, load_astral, vwap


def usual(x, n=14):
    """Average of the last n earlier days that have a value in that slot."""
    out = np.full(x.shape, np.nan)
    for j in range(x.shape[1]):
        s = pd.Series(x[:, j])
        out[:, j] = s.dropna().rolling(n).mean().reindex(s.index).ffill().shift(1).to_numpy()
    return out


def s1(a, days, last):
    """Daily return before costs, sides traded and cost per side in price terms, all at the paper's size."""
    o, c = a[0], a[3]
    i = np.arange(len(c))
    close = c[i, last]
    size = np.minimum(4, 0.02 / pd.Series(close).pct_change().rolling(14).std().shift(1).to_numpy())
    prev = np.r_[np.nan, close[:-1]][:, None]
    u, v = usual(np.abs(c / o[:, :1] - 1)), vwap(a)
    up, lo = np.maximum(o[:, :1], prev) * (1 + u), np.minimum(o[:, :1], prev) * (1 - u)
    want = np.where(c > np.maximum(up, v), 1, np.where(c < np.minimum(lo, v), -1, 0))
    out = []
    for d in range(len(c)):
        p, e = 0, 0.0
        for s in range(last[d] + 1):
            w, x = (0, c[d, s]) if s == last[d] else (want[d, s], o[d, s + 1])
            if w != p:
                if p:
                    out.append((d, p, p * (x / e - 1)))
                p, e = w, x
    t = np.array(out)
    t = t[t[:, 0] >= 15]
    k = t[:, 0].astype(int)
    g, n = np.zeros(len(c)), np.zeros(len(c))
    np.add.at(g, k, t[:, 2] * size[k])
    np.add.at(n, k, 2 * size[k])
    idx = pd.to_datetime(np.array(days))[15:]
    return pd.DataFrame(dict(g=g[15:], n=n[15:], px=o[15:, 0]), idx), t


def net(f, extra=0.0):
    return f.g - f.n * (np.maximum(0.01 / f.px, 0.6e-4) + extra)


def T(x):
    return x.mean() / x.std() * len(x) ** 0.5


def row(x, x_more):
    h, e = len(x) // 2, x.cumsum()
    y = x.groupby(x.index.year).sum()
    return dict(first=str(x.index[0].date()), days=len(x), t=T(x), sharpe=T(x) / len(x) ** 0.5 * 252**0.5, year=x.mean() * 25200, year_more_cost=x_more.mean() * 25200,
                half1=x[:h].mean() * 25200, half2=x[h:].mean() * 25200, fall=(e.cummax().clip(lower=0) - e).max() * 100, worst_day=x.min() * 100,
                years_up=f"{(y > 0).sum()}/{len(y)}", PASS=bool(T(x) >= 2.4 and min(x[:h].mean(), x[h:].mean(), x_more.mean()) > 0))


def load(folders):
    d = pd.concat([load_astral(f) for f in folders.split(",")]).drop_duplicates("t").sort_values("t")
    return d.set_index("t").resample("30min").agg(dict(open="first", high="max", low="min", close="last", volume="sum")).dropna().reset_index()


if __name__ == "__main__":
    final = "final" in sys.argv
    cut = pd.Timestamp("2024-01-01", tz="UTC")
    x, more, rows = {}, {}, {}
    for name, folders in (s.split("=") for s in sys.argv[1:] if "=" in s):
        d = load(folders)
        d = d[(d.t >= cut - pd.Timedelta(days=30)) & (d.t < pd.Timestamp("2026-10-01", tz="UTC"))] if final else d[d.t < cut]
        f, t = s1(*grid(d, 30, True))
        x[name], more[name] = net(f), net(f, 0.4e-4)
        rows[name] = row(x[name], more[name]) | dict(trades=len(t), won=(t[:, 2] > 0).mean() * 100, gross_bp=t[:, 2].mean() * 1e4,
                                                      long_bp=t[t[:, 1] > 0, 2].mean() * 1e4, short_bp=t[t[:, 1] < 0, 2].mean() * 1e4)
    X, M = pd.DataFrame(x).dropna(), pd.DataFrame(more).dropna()
    if len(X.columns) > 1:
        rows["I4"] = row(X.mean(axis=1), M.mean(axis=1))
        rows["SPY same days"] = row(X.SPY, M.SPY)
        X["I4"] = X.mean(axis=1)
    pd.set_option("display.width", 250)
    print(pd.DataFrame(rows).to_string(float_format=lambda v: f"{v:.2f}"))
    print((X.groupby(X.index.year).sum() * 100).round(1).to_string())
    print(X.corr().round(2).to_string())
