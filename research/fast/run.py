"""Test of RULES.md. Usage: python3 run.py spy=FOLDER_OF_5M_CSV us500=1M.parquet btc=FOLDER_OF_1M [final]"""
import glob, sys
import numba as nb, numpy as np, pandas as pd

COST = {"spy": 1e-4, "us500": 1e-4, "btc": 5e-4}
HOLD = pd.Timestamp("2024-01-01").date()


def load_astral(folder):
    d = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(folder + "/*.csv"))])
    d["t"] = pd.to_datetime(d.timestamp, utc=True)
    return d.drop_duplicates("t").sort_values("t")


def load_us500(path):
    d = pd.read_parquet(path)
    return d.assign(t=d.ts_utc, volume=d.ticks)


def load_btc(folder):
    d = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(folder + "/*.parquet"))])
    return d.drop_duplicates("t").sort_values("t")


def grid(d, step, stock):
    """Day x slot arrays of o, h, l, c, v; NaN where no bar."""
    t = d.t.dt.tz_convert("America/New_York") if stock else d.t
    m = (t.dt.hour * 60 + t.dt.minute).to_numpy() - (570 if stock else 0)
    n = (390 if stock else 1440) // step
    ok = (m >= 0) & (m < n * step)
    day = t.dt.date.to_numpy()[ok]
    days, i = np.unique(day, return_inverse=True)
    a = np.full((5, len(days), n), np.nan)
    for k, col in enumerate(["open", "high", "low", "close", "volume"]):
        a[k, i, m[ok] // step] = d[col].to_numpy(float)[ok]
    # keep days that have the first bar and at least 90% of the bars up to their last one
    have = ~np.isnan(a[3])
    last = n - 1 - have[:, ::-1].argmax(1)
    good = have[:, 0] & (have.sum(1) >= 0.9 * (last + 1)) & (last >= n // 2)
    a, days, last = a[:, good], days[good], last[good]
    # fill gaps: last close, no volume
    for r in range(len(days)):
        for s in range(1, last[r] + 1):
            if np.isnan(a[3, r, s]):
                a[:4, r, s] = a[3, r, s - 1]
                a[4, r, s] = 0
    return a, days, last


def usual(x, n=14):
    """Average of the previous n days in each slot (NaN until there are n)."""
    return pd.DataFrame(x).rolling(n, min_periods=n).mean().shift(1).to_numpy()


def vwap(a):
    v = np.nan_to_num(a[4])
    v = np.where(v.cumsum(1) == 0, 1.0, v)
    return (np.nan_to_num(a[1] + a[2] + a[3]) / 3 * v).cumsum(1) / v.cumsum(1)


def trades(want, o, last):
    """want[d, s] is decided at the close of bar s and filled at the open of s+1; flat at the open of the last bar."""
    out = []
    for d in range(len(o)):
        p, e = 0, 0.0
        for s in range(last[d]):
            w = 0 if s + 1 == last[d] else want[d, s]
            if w != p:
                x = o[d, s + 1]
                if p:
                    out.append((d, p, p * (x / e - 1)))
                p, e = w, x
    return np.array(out) if out else np.zeros((0, 3))


def r1(a, last, step):
    o, c = a[0], a[3]
    u = usual(np.abs(c / o[:, :1] - 1))
    prev = np.r_[np.nan, c[np.arange(len(c)), last][:-1]][:, None]
    up = np.maximum(o[:, :1], prev) * (1 + u)
    lo = np.minimum(o[:, :1], prev) * (1 - u)
    v = vwap(a)
    st = np.where(c > np.maximum(up, v), 1, np.where(c < np.minimum(lo, v), -1, 0))
    st[np.isnan(u) | np.isnan(prev)] = 0
    k = 30 // step
    want = np.zeros_like(st)
    for s in range(k - 1, c.shape[1]):
        want[:, s] = st[:, s - (s + 1) % k]
    return trades(want, o, last)


def r2(a, last, step):
    c, v = a[3], vwap(a)
    want = np.sign(np.nan_to_num(c - v)).astype(int)
    for s in range(1, c.shape[1]):
        want[:, s] = np.where(want[:, s] == 0, want[:, s - 1], want[:, s])
    return trades(want, a[0], last)


@nb.njit
def _r3(c, z, mv, last):
    want = np.zeros(c.shape, np.int64)
    for d in range(c.shape[0]):
        p, ref, tgt, stop, start, free = 0, 0.0, 0.0, 0.0, 0, 0
        for s in range(29, last[d] + 1):
            if p:
                g = p * (c[d, s] - ref)
                if g >= tgt or g <= -stop or s - start >= 60:
                    p, free = 0, s + 15
            elif s >= free and s <= last[d] - 60 and abs(z[d, s]) >= 4:
                p = -1 if z[d, s] > 0 else 1
                ref, tgt, stop, start = c[d, s], abs(mv[d, s]) / 2, abs(mv[d, s]) / 2, s
            want[d, s] = p
    return want


def r3(a, last, step):
    c = a[3]
    mv = np.full_like(c, np.nan)
    mv[:, 15:] = c[:, 15:] - c[:, :-15]
    rel = mv / c
    z = np.nan_to_num(rel / usual(np.abs(rel)), nan=0, posinf=0, neginf=0)
    return trades(_r3(c, z, np.nan_to_num(mv), last), a[0], last)


def report(name, tr, days, cost, lookback=14):
    n = len(days)
    g, t = np.zeros(n), np.zeros(n)
    np.add.at(g, tr[:, 0].astype(int), tr[:, 2])
    np.add.at(t, tr[:, 0].astype(int), 1)
    g, t, dd = g[lookback:], t[lookback:], np.array(days[lookback:])
    net = g - 2 * cost * t
    per = 365 if "btc" in name else 252
    T = lambda x: x.mean() / x.std(ddof=1) * len(x) ** 0.5
    h = len(net) // 2
    eq = net.cumsum()
    row = dict(test=name, first=str(dd[0]), last=str(dd[-1]), days=len(net), trades=int(t.sum()),
               win=((tr[:, 2] - 2 * cost) > 0).mean() * 100, gross_bp=tr[:, 2].mean() * 1e4,
               net_bp=(tr[:, 2].mean() - 2 * cost) * 1e4, breakeven_side_bp=tr[:, 2].mean() / 2 * 1e4,
               t_gross=T(g), t_net=T(net), sharpe=T(net) / len(net) ** 0.5 * per ** 0.5,
               half1_bp_day=net[:h].mean() * 1e4, half2_bp_day=net[h:].mean() * 1e4,
               year_pct=net.mean() * per * 100, fall_pct=(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]).max() * 100,
               long_bp=tr[tr[:, 1] > 0, 2].mean() * 1e4, short_bp=tr[tr[:, 1] < 0, 2].mean() * 1e4)
    row["PASS"] = bool(row["t_net"] >= 2.4 and row["half1_bp_day"] > 0 and row["half2_bp_day"] > 0)
    yr = pd.Series(net * 100, index=[x.year for x in dd]).groupby(level=0).sum().round(1).to_dict()
    return row, yr


if __name__ == "__main__":
    src = dict(x.split("=") for x in sys.argv[1:] if "=" in x)
    final = "final" in sys.argv
    rows = []
    for mk, path in src.items():
        load = {"spy": load_astral, "us500": load_us500, "btc": load_btc}[mk]
        d = load(path)
        if not final:
            d = d[d.t < pd.Timestamp(HOLD, tz="UTC")]
        else:
            d = d[d.t >= pd.Timestamp("2023-12-01", tz="UTC")]
        step = 5 if mk == "spy" else 1
        a, days, last = grid(d, step, mk != "btc")
        for nm, f in (("R1", r1), ("R2", r2), ("R3", r3)):
            if (mk == "spy") != (nm == "R1") and mk != "btc":
                continue
            b, bd, bl, bs = a, days, last, step
            if nm == "R1" and step == 1:
                w = d.set_index("t").resample("5min").agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                                           "volume": "sum"}).dropna().reset_index()
                bs = 5
                b, bd, bl = grid(w, 5, mk != "btc")
            tr = f(b, bl, bs)
            row, yr = report(f"{nm} {mk}", tr, bd, COST[mk])
            rows.append(row)
            print(row["test"], "by year, % after costs:", yr)
    pd.set_option("display.width", 250)
    print(pd.DataFrame(rows).set_index("test").T.to_string(float_format=lambda x: f"{x:.2f}"))
