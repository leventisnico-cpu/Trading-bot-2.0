"""python3 research/lessons/run.py first|second|final [A B]   See RULES.md."""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "new_markets"))
from run import judge, prices, simulate  # noqa: E402

PERIODS = {"first": ("1994-01-01", "2012-12-31"), "second": ("2013-01-01", "2019-12-31"),
           "final": ("2020-01-01", "2026-12-28")}
MARKS = {"first": (0.7, 2.0), "second": (0.4, 0.0), "final": (0.0, None)}
COST = 0.0005


def dip(end):
    px, goal, always = {}, {}, {}
    for etf, index in (("SPY", "^VIX"), ("QQQ", "^VXN")):
        p = prices(etf, end)
        vol = prices(index, end).close.reindex(p.index) / 100
        fall = p.close.pct_change() < -0.798 * vol.shift(1) / 252 ** 0.5
        size = (0.10 / vol).clip(upper=1) / 2
        px[etf], always[etf] = p, size
        goal[etf] = size * (fall.astype(float).rolling(5, min_periods=1).max() > 0)
    px = pd.concat(px, axis=1).sort_index()
    return px, pd.DataFrame(goal).reindex(px.index), pd.DataFrame(always).reindex(px.index)


def credit(end):
    p = prices("SPY", end)
    ratio = (prices("VWEHX", end).close / prices("VFITX", end).close).dropna()
    signal = sum((ratio / ratio.shift(n) > 1).astype(float) for n in (21, 63, 252)) / 3
    vol = p.close.pct_change().rolling(60).std() * 252 ** 0.5
    size = (0.06 / vol).clip(upper=1)
    px = pd.concat({"SPY": p}, axis=1)
    return px, pd.DataFrame({"SPY": signal.reindex(p.index).ffill() * size}), pd.DataFrame({"SPY": size})


def main(stage, ideas):
    start, end = PERIODS[stage]
    for name in ideas:
        px, goal, always = {"A": dip, "B": credit}[name](end)
        r, w = simulate(px, goal, COST)
        bench, _ = simulate(px, always, COST)
        res = judge(r[start:], bench[start:], 252)
        res["days_invested_pct"] = 100 * (w[start:].sum(axis=1) > 0).mean()
        need, t = MARKS[stage]
        ok = res["sharpe"] >= need and res["worst_fall_pct"] <= 10
        ok = ok and (t is None or (res["alpha_pct"] > 0 and res["alpha_t"] >= t))
        print(name, stage, start, end, "PASS" if ok else "FAIL")
        print("  ", {k: v if isinstance(v, str) else round(float(v), 2) for k, v in res.items()})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or ["A", "B"])
