"""python3 research/prove_it/run.py A|B|C first|second|final   See RULES.md."""

import datetime as dt
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "new_markets")]


from mini_prop_os.quant.statistics import deflated_sharpe_ratio  # noqa: E402
from run import URL, judge  # noqa: E402

US = ["SPY", "QQQ", "DIA", "IWM"]
WORLD = "EWA EWC EWD EWG EWH EWI EWJ EWK EWL EWM EWN EWO EWP EWQ EWS EWU EWW EWT EWY EWZ".split()
START = {"A": "2001-01-01", "B": "1998-01-01", "C": "1998-01-01"}
PERIODS = {"first": (None, "2012-12-31"), "second": ("2013-01-01", "2019-12-31"), "final": ("2020-01-01", "2026-12-28")}
MARKS = {"first": (0.7, 2.0), "second": (0.4, 0.0), "final": (0.0, 0.0)}
TRIALS = 54


def bars(symbol, end):
    """Daily bars up to `end`; every price scaled so that closes include dividends."""
    stop = int(dt.datetime.fromisoformat(end + "T23:59:59+00:00").timestamp())
    req = urllib.request.Request(URL % (urllib.parse.quote(symbol), stop), headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    days = pd.to_datetime(np.array(d["timestamp"]) + d["meta"]["gmtoffset"], unit="s").normalize()
    f = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")}, index=days, dtype=float)
    f["adj"] = np.array(d["indicators"]["adjclose"][0]["adjclose"], dtype=float)
    f = f[~f.index.duplicated(keep="last")].dropna()
    scale = f.adj / f.close
    return f[["open", "high", "low", "close"]].mul(scale, axis=0)[:end]


def panel(symbols, end):
    raw = {s: bars(s, end) for s in symbols}
    return {k: pd.DataFrame({s: b[k] for s, b in raw.items()}).sort_index() for k in ("open", "high", "low", "close")}


def account(weight, px, cost, next_open=False):
    """weight[t] is decided at close t. Traded at that close, or at the next open."""
    w = weight.fillna(0.0)
    traded = w.diff().abs().fillna(w.abs())
    if not next_open:
        day = px["close"].pct_change(fill_method=None).fillna(0.0)
        return (w.shift() * day).sum(axis=1) - traded.shift().sum(axis=1).fillna(0.0) * cost
    night = (px["open"] / px["close"].shift() - 1).fillna(0.0)
    day = (px["close"] / px["open"] - 1).fillna(0.0)
    return (w.shift(2, fill_value=0.0) * night + w.shift(fill_value=0.0) * day).sum(axis=1) - traded.shift().sum(axis=1).fillna(0.0) * cost


def weak_close(px, risk, cap):
    size = (risk / px["close"].pct_change(fill_method=None).rolling(60).std()).clip(upper=cap)
    span = px["high"] - px["low"]
    strength = ((px["close"] - px["low"]) / span.where(span > 0))
    return size.where(strength < 0.10, 0.0), size


def leaders(px):
    close = px["close"]
    past = close.shift(21) / close.shift(252) - 1
    average = close.pct_change(fill_method=None).mean(axis=1)
    size = (0.06 / (average.rolling(60).std() * 252 ** 0.5)).clip(upper=1)
    best = (past.rank(axis=1, ascending=False) <= 5).astype(float)
    everyone = past.notna().astype(float)
    last = close.index.to_series().groupby(close.index.to_period("M")).max()
    last = last[last < close.index[-1]]   # the final month may be unfinished
    def monthly(pick):
        w = pick.div(pick.sum(axis=1).replace(0, np.nan), axis=0).mul(size, axis=0)
        return w.loc[last].reindex(close.index).ffill().fillna(0.0)
    return monthly(best), monthly(everyone)


def run(idea, end):
    px = panel(US if idea == "A" else WORLD, end)
    if idea == "C":
        w, base = leaders(px)
        return account(w, px, 0.0005, True), account(base, px, 0.0005, True), None, w
    w, base = weak_close(px, 0.00125, 0.25) if idea == "A" else weak_close(px, 0.00025, 0.05)
    cost = 0.0002 if idea == "A" else 0.0005
    return account(w, px, cost), account(base, px, cost), account(w, px, cost, True), w


def main(idea, stage):
    start, end = PERIODS[stage]
    start = start or START[idea]
    r, bench, late, w = run(idea, end)
    res = judge(r[start:], bench[start:], 252)
    need, t = MARKS[stage]
    ok = res["sharpe"] >= need and res["worst_fall_pct"] <= 10 and res["alpha_pct"] > 0 and res["alpha_t"] >= t
    if late is not None:
        res["next_open_yearly_pct"] = 100 * 252 * late[start:].mean()
        res["next_open_sharpe"] = late[start:].mean() / late[start:].std() * 252 ** 0.5
        ok = ok and res["next_open_yearly_pct"] > 0
    whole = r[START[idea]:]
    years = len(whole) / 252
    daily = whole.mean() / whole.std()
    res["trades"] = int(((w > 0) & (w.shift() == 0)).loc[start:].sum().sum())
    res["beats_luck_pct"] = 100 * deflated_sharpe_ratio(daily, len(whole), TRIALS, 1 / years / 252,
                                                        float(whole.skew()), float(whole.kurt()) + 3)
    print(idea, stage, start, end, "PASS" if ok else "FAIL")
    print("  ", {k: v if isinstance(v, str) else round(float(v), 2) for k, v in res.items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
