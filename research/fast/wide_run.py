"""Rounds 1 and 2 of WIDE_RULES.md. Usage: python3 wide_run.py FROM TO CSV_FOLDER [CSV_FOLDER ...] [rules=K1,W3]"""
import sys
import numpy as np
import pandas as pd
import run
from daytype_run import T, usual
from pathlib import Path

run.usual = usual
FED = set(pd.to_datetime((Path(__file__).parent / "fomc_dates.txt").read_text().split()))
FALLS = [("2007-10-10", "2009-03-09"), ("2011-07-22", "2011-10-03"), ("2018-10-01", "2018-12-24"), ("2020-02-20", "2020-03-23"), ("2022-01-04", "2022-10-12")]
S = lambda hh, mm: (hh * 60 + mm - 570) // 5 - 1  # the bar that closes at this time


def rsi(c, n):
    d = c.diff()
    up, dn = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(), (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def s1_want(a):
    """S1's position after each bar (it only changes at the half-hour looks)."""
    o, c = a[0], a[3]
    i = np.arange(len(c))
    close = c[i, (~np.isnan(c)).cumsum(1).argmax(1)]
    prev = np.r_[np.nan, close[:-1]][:, None]
    u, v = usual(np.abs(c / o[:, :1] - 1)), run.vwap(a)
    up, lo = np.maximum(o[:, :1], prev) * (1 + u), np.minimum(o[:, :1], prev) * (1 - u)
    w = np.where(c > np.maximum(up, v), 1, np.where(c < np.minimum(lo, v), -1, 0))
    out = np.zeros(w.shape, int)
    for k in range(5, w.shape[1]):
        out[:, k] = w[:, k] if (k + 1) % 6 == 0 else out[:, k - 1]
    return out


def signals(a, last, idx):
    o5, h, l, c = a[0], a[1], a[2], a[3]
    D, n = c.shape
    i = np.arange(D)
    o, v = o5[:, 0], run.vwap(a)
    day = pd.DataFrame(dict(c=c[i, last], h=np.nanmax(h, 1), l=np.nanmin(l, 1)))
    y = day.shift(1)
    dc = day.c
    y["unit"] = dc.pct_change().rolling(14).std().shift(1)
    y["ret"] = dc.pct_change().shift(1)
    for m in (5, 50, 200, 250):
        y[f"m{m}"] = dc.rolling(m).mean().shift(1)
    y["r3"], y["r5"], y["low20"] = rsi(dc, 3).shift(1), rsi(dc, 5).shift(1), (dc <= dc.rolling(20).min()).shift(1)
    rng = (day.h / day.l - 1)
    y["nr4"] = (rng <= rng.rolling(4).min()).shift(1)
    y["prev_unit"] = dc.pct_change().rolling(14).std().shift(2)
    y = {k: x.to_numpy(float) for k, x in y.items()}
    unit, pc = y["unit"], y["c"]
    gap, bear, wild = o / pc - 1, pc < y["m200"], unit >= 0.012
    move = c / pc[:, None] - 1
    ten, noon = S(10, 0), S(12, 0)

    def one(entry, first, final, stop):
        """First signal between two bars, held until a close where stop(d, side, k) is true; one trade a day."""
        w = np.zeros((D, n), int)
        for d in range(1, D):
            for k in range(first, min(final, last[d]) + 1):
                s = int(entry[d, k])
                if s:
                    for j in range(k, last[d] + 1):
                        if j > k and stop(d, s, j):
                            break
                        w[d, j] = s
                    break
        return w

    def at(k, side):
        e = np.zeros((D, n))
        e[:, k] = np.nan_to_num(np.where(side, side, 0))
        return e

    never = lambda d, s, j: False
    thru_open = lambda d, s, j: s * (c[d, j] - o[d]) < 0
    side = lambda x: np.nan_to_num(np.sign(x))
    out = {}
    big = np.abs(gap) >= 0.5 * unit
    g = side(gap)
    further = g * (c[:, ten] - o) > 0
    out["W1"] = one(at(ten, g * (big & further)), ten, ten, thru_open)
    hi6, lo6 = h[:, :6].max(1), l[:, :6].min(1)
    out["W2"] = one(at(ten, -g * (big & (g * (c[:, ten] - o) < 0))), ten, ten, lambda d, s, j: c[d, j] < lo6[d] if s > 0 else c[d, j] > hi6[d])
    out["W3"] = one(at(0, side(c[:, 0] - o)), 0, 0, lambda d, s, j: c[d, j] < l[d, 0] if s > 0 else c[d, j] > h[d, 0])

    def orb(m):
        top, low = h[:, :m].max(1), l[:, :m].min(1)
        e = np.where(c > top[:, None], 1, np.where(c < low[:, None], -1, 0))
        return e, lambda d, s, j: c[d, j] < low[d] if s > 0 else c[d, j] > top[d]

    e30, st30 = orb(6)
    e60, st60 = orb(12)
    late = S(15, 30)
    out["W4"], out["W5"] = one(e30, 6, late, st30), one(e60, 12, late, st60)
    out["W6"] = one(at(late, side(move[:, ten])), late, late, never)
    out["W7"] = one(at(late, side(move[:, late]) * (np.abs(move[:, late]) >= unit)), late, late, never)
    two = S(14, 0)
    out["W8"] = one(at(two, side(move[:, two]) * (np.abs(move[:, two]) >= unit)), two, two, never)
    fo = c[:, noon] / o - 1
    out["W9"] = one(at(noon, side(fo) * (np.abs(fo) >= 0.5 * unit)), noon, noon, thru_open)

    flat = c[~np.isnan(c)]
    put = lambda s: (lambda z: (z.__setitem__(~np.isnan(c), s), z)[1])(np.full(c.shape, np.nan))
    fs = pd.Series(flat)
    ema = lambda s, m: s.ewm(span=m, adjust=False).mean()
    x = put(np.sign(ema(fs, 9) - ema(fs, 20)))
    macd = ema(fs, 12) - ema(fs, 26)
    z = put(np.sign(macd - ema(macd, 9)))
    for name, q in (("W10", x), ("W14", z)):
        w = np.nan_to_num(q).astype(int)
        w[:, :ten] = 0
        out[name] = w
    r14, mid, sd = put(rsi(fs, 14)), put(fs.rolling(20).mean()), put(fs.rolling(20).std())
    w11, w12, w13 = (np.zeros((D, n), int) for _ in range(3))
    for d in range(1, D):
        p11 = p12 = p13 = 0
        for k in range(ten, last[d] + 1):
            if k >= 20:
                p11 = 1 if c[d, k] > h[d, k - 20:k].max() else -1 if c[d, k] < l[d, k - 20:k].min() else p11
            if p12 * (c[d, k] - mid[d, k]) >= 0:
                p12 = 0
            if not p12 and abs(c[d, k] - mid[d, k]) > 2 * sd[d, k]:
                p12 = -int(np.sign(c[d, k] - mid[d, k]))
            if p13 * (r14[d, k] - 50) >= 0:
                p13 = 0
            if not p13:
                p13 = 1 if r14[d, k] < 30 else -1 if r14[d, k] > 70 else 0
            w11[d, k], w12[d, k], w13[d, k] = p11, p12, p13
    out |= dict(W11=w11, W12=w12, W13=w13)
    f12 = c[:, :12] - v[:, :12]
    across = lambda d, s, j: s * (c[d, j] - v[d, j]) < 0
    out["W15"] = one(at(11, (f12 > 0).all(1) * 1 - (f12 < 0).all(1) * 1), 11, 11, across)
    s1, dow = s1_want(a), idx.dayofweek.to_numpy()
    only = lambda w, m: w * np.asarray(m, bool)[:, None]
    out["W16"], out["W17"], out["W18"] = only(s1, y["nr4"] == 1), only(s1, y["r5"] < 50), only(s1, dow >= 2)

    def allday(m, s, until=n):
        w = np.zeros((D, n), int)
        w[np.asarray(m, bool), :until] = s
        return w

    bad = y["ret"] <= -1.5 * y["prev_unit"]
    out["W19"] = allday(bad, 1)
    out["W20"] = allday((dow == 1) & (y["ret"] < 0) & (np.r_[9, dow[:-1]] == 0), 1)
    mth = pd.Series(idx.month)
    # the last session of a month is known from the exchange calendar: the next business day (holidays aside) is in another month
    nxt = pd.Series((idx + pd.offsets.BDay(1)).month)
    nth = mth.groupby((mth != mth.shift()).cumsum()).cumcount()
    out["W21"] = allday((nxt != mth) | (nth < 3), 1)
    out["W22"] = allday([t in FED for t in idx], 1, S(12, 25))
    short = np.minimum(s1, 0)
    out["K1"], out["K2"] = only(short, bear), only(short, wild)
    out["K3"] = one(at(ten, -1 * (bear & big & (gap < 0) & (c[:, ten] < o))), ten, ten, thru_open)
    out["K4"] = one(-1 * ((c < y["l"][:, None]) & bear[:, None]), 0, late, across)
    out["K5"], out["K6"] = np.minimum(out["W8"], 0), np.minimum(out["W7"], 0)
    k7 = np.zeros((D, n), int)
    for d in np.flatnonzero(bear):
        p = 0
        for k in range(1, last[d] + 1):
            under, was = c[d, k] < v[d, k], c[d, k - 1] >= v[d, k - 1]
            p = 0 if not under else -1 if was and S(10, 30) <= k <= late else p
            k7[d, k] = p
    out["K7"] = k7
    out["K8"] = allday(bad, -1)
    out["K9"] = allday((pc < 0.98 * y["m250"]) & (pc > y["m5"]) & (y["r3"] > 70), -1)
    out["K10"] = one(np.minimum(e30, 0) * bear[:, None], 6, late, st30)
    out["K11"] = one(at(ten, -1 * (bear & (c[:, ten] < np.minimum(o, v[:, ten])))), ten, ten, thru_open)
    out["K12"] = allday((y["m50"] < y["m200"]) & (pc < y["m50"]), -1)
    out["K13"] = allday((y["low20"] == 1) & wild, -1)
    return out, unit


def nets(a, days, last, start, end):
    idx = pd.DatetimeIndex(pd.to_datetime(np.array(days)))
    want, unit = signals(a, last, idx)
    size, o = np.nan_to_num(np.minimum(4, 0.02 / unit)), a[0][:, 0]
    m = (idx >= start) & (idx <= end) & ~np.isnan(unit)
    res = {}
    for name, w in want.items():
        t = run.trades(w, a[0], last)
        t = t[m[t[:, 0].astype(int)]]
        k = t[:, 0].astype(int)
        cols = []
        for more in (0, 0.4e-4):
            g = np.zeros(len(idx))
            np.add.at(g, k, t[:, 2] - 2 * (np.maximum(0.01 / o[k], 0.6e-4) + more))
            cols.append(pd.Series((g * size)[m], idx[m]))
        res[name] = (cols[0], cols[1], t)
    return res


def row(x, more, t):
    yr = x.groupby(x.index.year).sum()
    inside = np.zeros(len(x), bool)
    for f, e in FALLS:
        inside |= (x.index >= f) & (x.index <= e)
    return dict(trades=len(t), won=(t[:, 2] > 0).mean() * 100, gross_bp=t[:, 2].mean() * 1e4, t=T(x), sharpe=T(x) / len(x) ** 0.5 * 252**0.5, year=x.mean() * 25200,
                more_cost=more.mean() * 25200, no_best_year=(yr.sum() - yr.max()) * 100, up=f"{(yr > 0).sum()}/{len(yr)}",
                fall=(x.cumsum().cummax().clip(lower=0) - x.cumsum()).max() * 100, in_falls=x[inside].sum() * 100, rest=x[~inside].sum() * 100)


if __name__ == "__main__":
    start, end = sys.argv[1:3]
    rules = next((s[6:].split(",") for s in sys.argv if s.startswith("rules=")), None)
    d = pd.concat([run.load_astral(f) for f in sys.argv[3:] if "=" not in f]).drop_duplicates("t").sort_values("t")
    a, days, last = run.grid(d[d.t < pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)], 5, True)
    r = pd.DataFrame({k: row(*x) for k, x in nets(a, days, last, start, end).items() if not rules or k in rules}).T
    r["ROUND1"] = (r.t >= 1.65) & (r.more_cost > 0) & (r.no_best_year > 0) & (r.trades >= 20)
    pd.set_option("display.width", 250)
    print(r.to_string(float_format=lambda v: f"{v:.2f}"))
