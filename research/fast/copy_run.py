"""Test of COPY_RULES.md. Usage: python3 copy_run.py FOLDER_OF_5M_CSV [final]"""
import sys
import numpy as np, pandas as pd
from run import grid, load_astral, r1, trades

COST = 0.6e-4


def daily(a, last):
    """Yesterday's open, high, low, close per day, and the size for today. Uses only earlier days."""
    i = np.arange(len(last))
    o, h, l, c = a[0][:, 0], np.nanmax(a[1], 1), np.nanmin(a[2], 1), a[3][i, last]
    s = pd.Series(c).pct_change().rolling(14).std().shift(1).to_numpy()
    y = {k: np.r_[np.nan, v[:-1]] for k, v in dict(o=o, h=h, l=l, c=c).items()}
    rng = pd.Series(h - l)
    y["nr7"] = (rng <= rng.rolling(7).min()).shift(1, fill_value=False).to_numpy()
    y["stretch"] = pd.Series(np.minimum(h - o, o - l)).rolling(10).mean().shift(1).to_numpy()
    return y, np.minimum(4, 0.02 / s)


def breakout(a, last, width, stop, ok):
    """First close beyond open +- width; out on a close beyond open -+ stop; one trade a day."""
    c, o = a[3], a[0][:, 0]
    want = np.zeros(c.shape, int)
    for d in np.flatnonzero(ok & ~np.isnan(width)):
        p = 0
        for s in range(last[d] + 1):
            m = c[d, s] - o[d]
            if not p and abs(m) > width[d]:
                p = 1 if m > 0 else -1
            elif p and p * m < -stop[d]:
                break
            want[d, s] = p
    return want


def signals(a, last):
    y, _ = daily(a, last)
    c, n = a[3], a.shape[2]
    s2 = np.zeros(c.shape, int)
    s2[:, 71:] = np.nan_to_num(np.sign(c[:, 71] - y["c"])).astype(int)[:, None]  # bar 71 closes at 15:30
    all_ = np.ones(len(last), bool)
    half = 0.5 * (y["h"] - y["l"])
    s3 = breakout(a, last, half, 0 * half, all_)
    s4 = breakout(a, last, y["stretch"], y["stretch"], y["nr7"])
    ibs = (y["c"] - y["l"]) / (y["h"] - y["l"])
    s5 = np.repeat(np.where(ibs < 0.2, 1, np.where(ibs > 0.8, -1, 0))[:, None], n, 1)
    s6 = np.zeros(c.shape, int)
    for d in range(1, len(last)):
        p, below, above = 0, False, False
        for s in range(n):
            if (s + 1) % 3 == 0:
                if c[d, s] < y["l"][d]:
                    below = True
                elif below:
                    p, below = 1, False
                if c[d, s] > y["h"][d]:
                    above = True
                elif above:
                    p, above = -1, False
            s6[d, s] = p
    return dict(S2=s2, S3=s3, S4=s4, S5=s5, S6=s6)


def run(a, days, last, skip=15):
    _, size = daily(a, last)
    tr = {"S1": r1(a, last, 5)} | {k: trades(w, a[0], last) for k, w in signals(a, last).items()}
    G, N = {}, {}
    for k, t in tr.items():
        g, n = np.zeros(len(days)), np.zeros(len(days))
        np.add.at(g, t[:, 0].astype(int), t[:, 2])
        np.add.at(n, t[:, 0].astype(int), 1)
        G[k], N[k] = (g * size)[skip:], (n * size)[skip:]
    G["S7"], N["S7"] = sum(G.values()) / 6, sum(N.values()) / 6
    G["S8"], N["S8"] = ((x["S1"] + x["S3"] + x["S4"]) / 3 for x in (G, N))
    idx = pd.to_datetime(np.array(days[skip:]))
    T = lambda x: x.mean() / x.std(ddof=1) * len(x) ** 0.5
    rows, nets = [], {}
    for k in sorted(G):
        net = pd.Series(G[k] - 2 * COST * N[k], idx)
        nets[k] = net
        h, eq = len(net) // 2, net.cumsum()
        r = dict(rule=k, days=len(net), t_gross=T(G[k]), t_net=T(net), sharpe=T(net) / len(net) ** .5 * 252 ** .5,
                 year_pct=net.mean() * 25200, year_pct_1bp=(G[k] - 2e-4 * N[k]).mean() * 25200, half1=net[:h].mean() * 25200,
                 half2=net[h:].mean() * 25200, fall_pct=(eq.cummax().clip(lower=0) - eq).max() * 100, zero_bp=G[k].sum() / N[k].sum() / 2 * 1e4)
        if k in tr:
            t = tr[k][tr[k][:, 0] >= skip]
            r |= dict(trades=len(t), won=(t[:, 2] > 2 * COST).mean() * 100, gross_bp=t[:, 2].mean() * 1e4,
                      long_bp=t[t[:, 1] > 0, 2].mean() * 1e4, short_bp=t[t[:, 1] < 0, 2].mean() * 1e4)
        by = net.groupby(net.index.year).sum()
        r["no_best_year"] = (by.sum() - by.max()) * 100
        r["PASS"] = bool(r["t_net"] >= 2.4 and min(r["half1"], r["half2"], r["year_pct_1bp"], r["no_best_year"]) > 0)
        rows.append(r)
    return pd.DataFrame(rows).set_index("rule"), pd.DataFrame(nets)


if __name__ == "__main__":
    d = load_astral(sys.argv[1])
    cut = pd.Timestamp("2024-01-01", tz="UTC")
    d = d[(d.t >= cut - pd.Timedelta(days=30)) & (d.t < pd.Timestamp("2026-10-01", tz="UTC"))] if "final" in sys.argv else d[d.t < cut]
    a, days, last = grid(d, 5, True)
    res, nets = run(a, days, last)
    pd.set_option("display.width", 250)
    print(res.T.to_string(float_format=lambda x: f"{x:.2f}"))
    print((nets.groupby(nets.index.year).sum() * 100).round(1).to_string())
    print(nets.corr().round(2).to_string())
