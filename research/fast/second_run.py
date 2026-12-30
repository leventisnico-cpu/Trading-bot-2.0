"""Test of SECOND_RULES.md. Usage: python3 second_run.py CSV_FOLDER [CSV_FOLDER ...]"""
import sys
import numpy as np
import pandas as pd
from copy_run import COST, daily
from run import grid, load_astral, r1, trades, usual, vwap


def signals(a, last):
    y, _ = daily(a, last)
    o, c, v = a[0][:, 0], a[3], np.nan_to_num(a[4])
    D, n = c.shape
    gap = np.nan_to_num(np.sign(o - y["c"])).astype(int)
    f1 = np.repeat(-gap[:, None], n, 1)
    f2, f3, f4 = (np.zeros((D, n), int) for _ in range(3))
    vw = vwap(a)
    typ = np.nan_to_num(a[1] + a[2] + a[3]) / 3
    sd = np.sqrt(np.maximum((typ**2 * v).cumsum(1) / np.maximum(v.cumsum(1), 1) - vw**2, 0))
    z = np.nan_to_num((c - vw) / np.where(sd > 0, sd, np.nan))
    u = usual(np.abs(c / o[:, None] - 1))
    up, lo = np.maximum(o, y["c"])[:, None] * (1 + u), np.minimum(o, y["c"])[:, None] * (1 - u)
    for d in range(1, D):
        g = o[d] - y["c"][d]
        if o[d] > y["h"][d] or o[d] < y["l"][d]:
            s = -np.sign(g)
            for k in range(last[d] + 1):
                if s * (c[d, k] - o[d]) >= abs(g) or s * (c[d, k] - o[d]) <= -abs(g):
                    break
                f2[d, k] = s
        p, ready = 0, True
        for k in range(5, last[d] + 1):
            if p and (p * z[d, k] >= 0 or abs(z[d, k]) > 3):
                p, ready = 0, False
            if abs(z[d, k]) <= 2:
                ready = True
            elif not p and ready and k <= 71 and abs(z[d, k]) <= 3:
                p, ready = -int(np.sign(z[d, k])), False
            f3[d, k] = p
        p = 0
        for k in range(5, last[d] + 1):
            if (k + 1) % 6 == 0 and not np.isnan(u[d, k]):
                m = c[d, k] - o[d]
                inside = lo[d, k] <= c[d, k] <= up[d, k]
                edge = up[d, k] - o[d] if m > 0 else o[d] - lo[d, k]
                if not inside or p * m >= 0:
                    p = 0
                if not p and inside and abs(m) > edge / 2:
                    p = -int(np.sign(m))
            f4[d, k] = p
    return dict(F1=f1, F2=f2, F3=f3, F4=f4)


def T(x):
    return x.mean() / x.std(ddof=1) * len(x) ** 0.5


def run(a, days, last, skip=15):
    _, size = daily(a, last)
    idx = pd.to_datetime(np.array(days[skip:]))

    def day(t, cost):
        g = np.zeros(len(days))
        np.add.at(g, t[:, 0].astype(int), t[:, 2] - 2 * cost)
        return pd.Series((g * size)[skip:], idx)

    s1 = day(r1(a, last, 5), COST)
    sh = lambda x: T(x) / len(x) ** 0.5 * 252**0.5
    rows, nets = [], {"S1": s1}
    for k, w in signals(a, last).items():
        t = trades(w, a[0], last)
        t = t[t[:, 0] >= skip]
        x, h = day(t, COST), len(idx) // 2
        nets[k], e = x, x.cumsum()
        mix = (s1 + x) / 2
        r = dict(rule=k, trades=len(t), won=(t[:, 2] > 2 * COST).mean() * 100, gross_bp=t[:, 2].mean() * 1e4,
                 long_bp=t[t[:, 1] > 0, 2].mean() * 1e4, short_bp=t[t[:, 1] < 0, 2].mean() * 1e4, t_gross=T(day(t, 0)), t_net=T(x),
                 sharpe=sh(x), year=x.mean() * 25200, year_1bp=day(t, 1e-4).mean() * 25200, half1=x[:h].mean() * 25200,
                 half2=x[h:].mean() * 25200, on_s1_loss_bp=x[s1 < 0].mean() * 1e4, corr_s1=x.corr(s1), mix_sharpe=sh(mix), s1_sharpe=sh(s1),
                 fall=(e.cummax().clip(lower=0) - e).max() * 100)
        r["PASS"] = bool(r["t_net"] >= 2.4 and min(r["half1"], r["half2"], r["year_1bp"], r["on_s1_loss_bp"]) > 0 and r["mix_sharpe"] > r["s1_sharpe"])
        rows.append(r)
    return pd.DataFrame(rows).set_index("rule"), pd.DataFrame(nets)


if __name__ == "__main__":
    d = pd.concat([load_astral(f) for f in sys.argv[1:]]).drop_duplicates("t").sort_values("t")
    a, days, last = grid(d[d.t < pd.Timestamp("2024-01-01", tz="UTC")], 5, True)
    res, nets = run(a, days, last)
    pd.set_option("display.width", 250)
    print(res.T.to_string(float_format=lambda x: f"{x:.2f}"))
    print((nets.groupby(nets.index.year).sum() * 100).round(1).to_string())
