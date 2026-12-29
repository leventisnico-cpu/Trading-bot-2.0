"""python3 research/new_markets/run.py first|second|final   See RULES.md."""

import datetime as dt
import json
import sys
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

URL = "https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=0&period2=%d&interval=1d"
PERIODS = {
    "A": {"first": ("2011-10-05", "2017-12-31"), "second": ("2018-01-01", "2023-12-31"),
          "final": ("2024-01-01", "2026-12-28")},
    "B": {"first": ("2015-10-01", "2019-12-31"), "second": ("2020-01-01", "2023-12-31"),
          "final": ("2024-01-01", "2026-12-28")},
}
MARKS = {"first": (0.7, 1.65), "second": (0.4, 0.0), "final": (0.0, None)}


def prices(symbol, end):
    """Daily open and close, adjusted for splits and dividends, up to `end` and no further."""
    stop = int(dt.datetime.fromisoformat(end + "T23:59:59+00:00").timestamp())
    req = urllib.request.Request(URL % (urllib.parse.quote(symbol), stop), headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
    q, off = d["indicators"]["quote"][0], d["meta"]["gmtoffset"]
    f = pd.DataFrame({"open": q["open"], "close": q["close"], "adj": d["indicators"]["adjclose"][0]["adjclose"]},
                     index=pd.to_datetime(np.array(d["timestamp"]) + off, unit="s").normalize(), dtype=float)
    f = f[~f.index.duplicated(keep="last")].dropna()
    return pd.DataFrame({"open": f.open * f.adj / f.close, "close": f.adj})[:end]


def simulate(px, target, cost):
    """Account returns. target[t] is decided at close t and traded at the next open.

    The holding drifts between trades. Cash earns nothing."""
    out = pd.Series(0.0, px.index)
    w = pd.DataFrame(0.0, px.index, px.columns.levels[0] if px.columns.nlevels > 1 else ["x"])
    hold = np.zeros(w.shape[1])
    o, c = (px.xs(k, axis=1, level=1)[w.columns].to_numpy() for k in ("open", "close"))
    goal = target[w.columns].to_numpy()
    for i in range(1, len(px)):
        night = np.nan_to_num(o[i] / c[i - 1] - 1)
        g1 = 1 + hold @ night
        hold = hold * (1 + night) / g1
        want = np.nan_to_num(goal[i - 1])
        move = (abs(want - hold) > 0.2 * hold) | ((want == 0) & (hold > 0))
        traded = np.where(move, abs(want - hold), 0).sum()
        hold = np.where(move, want, hold)
        day = np.nan_to_num(c[i] / o[i] - 1)
        g2 = (1 - traded * cost) * (1 + hold @ day)
        out.iloc[i] = g1 * g2 - 1
        hold = hold * (1 + day) / (1 + hold @ day)
        w.iloc[i] = hold
    return out, w


def idea_a(end):
    svxy, spy = prices("SVXY", end), prices("SPY", end)
    vix, vix3m = prices("^VIX", end).close, prices("^VIX3M", end).close
    calm = (vix.reindex(svxy.index) < vix3m.reindex(svxy.index)).astype(float)
    size = 0.08 * np.where(svxy.index >= "2018-02-27", 2, 1)   # decided the close before -0.5x began
    r, w = simulate(pd.concat({"SVXY": svxy}, axis=1), pd.DataFrame({"SVXY": calm * size}), 0.0005)
    return r, w, spy.close.pct_change().reindex(r.index)


def crypto(end):
    """Prices, trend signal and volatility-based size, decided at each close."""
    px = pd.concat({s: prices(s, end) for s in ("BTC-USD", "ETH-USD")}, axis=1).sort_index()
    close = px.xs("close", axis=1, level=1)
    signal = sum((close / close.shift(n) - 1 > 0).astype(float) for n in (21, 63, 252)) / 3
    vol = close.pct_change(fill_method=None).rolling(60).std() * 365 ** 0.5
    base = (0.04 / vol).clip(upper=0.5).where(close.shift(252).notna())
    return px, signal, base


def idea_b(end):
    px, signal, base = crypto(end)
    r, w = simulate(px, signal * base, 0.002)
    passive, _ = simulate(px, base, 0.002)
    return r, w, passive


def judge(r, bench, per_year):
    curve = (1 + r).cumprod()
    fall = 1 - curve / curve.cummax().clip(lower=1)
    x = np.column_stack([np.ones(len(r)), bench.fillna(0)])
    beta, *_ = np.linalg.lstsq(x, r, rcond=None)
    e = r.to_numpy() - x @ beta
    xx = np.linalg.inv(x.T @ x)
    cov = xx @ (x * e[:, None] ** 2).T @ x @ xx
    return {"sharpe": r.mean() / r.std() * per_year ** 0.5, "yearly_pct": 100 * (curve.iloc[-1] ** (per_year / len(r)) - 1),
            "vol_pct": 100 * r.std() * per_year ** 0.5, "worst_fall_pct": 100 * fall.max(),
            "worst_day_pct": 100 * r.min(), "worst_day": str(r.idxmin().date()),
            "alpha_pct": 100 * beta[0] * per_year, "alpha_t": beta[0] / cov[0, 0] ** 0.5, "beta": beta[1],
            "bench_sharpe": bench.mean() / bench.std() * per_year ** 0.5}


def main(stage, ideas):
    for name in ideas:
        start, end = PERIODS[name][stage]
        r, w, bench = (idea_a if name == "A" else idea_b)(end)
        res = judge(r[start:], bench[start:], 252 if name == "A" else 365)
        res["days_invested_pct"] = 100 * (w[start:].sum(axis=1) > 0).mean()
        need, t = MARKS[stage]
        ok = res["sharpe"] >= need and res["worst_fall_pct"] <= 10
        ok = ok and (t is None or (res["alpha_pct"] > 0 and res["alpha_t"] >= t))
        print(name, stage, start, end, "PASS" if ok else "FAIL")
        print("  ", {k: round(float(v), 2) if not isinstance(v, str) else v for k, v in res.items()})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or ["A", "B"])
