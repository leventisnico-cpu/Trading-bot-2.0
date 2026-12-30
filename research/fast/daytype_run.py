"""Test of DAYTYPE_RULES.md. Usage: python3 daytype_run.py SPY5=FOLDERS SPY=FOLDERS QQQ=FOLDER DIA=FOLDER IWM=FOLDER"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import run
import second_run
from copy_run import daily
from index_run import T, load, s1, usual

run.usual = second_run.usual = usual  # the version that handles half days
FED = set(pd.to_datetime((Path(__file__).parent / "fomc_dates.txt").read_text().split()))


def frame(o, h, l, c, idx):
    """Kinds of day. Row d uses only days before d and today's open."""
    d = pd.DataFrame(dict(o=o, h=h, l=l, c=c), idx)
    sd = d.c.pct_change().rolling(14).std().shift(1)
    gap = (d.o / d.c.shift(1) - 1).abs()
    rng = (d.h / d.l - 1).shift(1)
    f = pd.DataFrame(index=idx)
    f["D1"] = (sd > sd.rolling(252).median()).where(sd.rolling(252).median().notna())
    f["rel_gap"] = gap / gap.rolling(14).mean().shift(1)
    f["D2"] = (f.rel_gap > 1).where(f.rel_gap.notna())
    f["D3"] = [not (x in FED or (x.weekday() == 4 and x.day <= 7)) for x in idx]
    f["D4"] = (rng < rng.rolling(14).mean().shift(1)).where(rng.rolling(14).mean().shift(1).notna())
    f["D5"] = (f[["D1", "D2", "D3", "D4"]].astype(float).sum(axis=1) >= 3).where(f.D1.notna())
    return f


def kinds(a, last, idx):
    i = np.arange(len(last))
    return frame(a[0][:, 0], np.nanmax(a[1], 1), np.nanmin(a[2], 1), a[3][i, last], idx)


def sharpe(x):
    return x.mean() / x.std() * 252**0.5


def verdict(x, more, base, gain):
    h = len(x) // 2
    r = dict(days=len(x), t=T(x), sharpe=sharpe(x), base=sharpe(base), sh1=sharpe(x[:h]), base1=sharpe(base[:h]), sh2=sharpe(x[h:]), base2=sharpe(base[h:]),
             year=x.mean() * 25200, year_more_cost=more.mean() * 25200, fall=(x.cumsum().cummax().clip(lower=0) - x.cumsum()).max() * 100, gain_t=gain)
    r["PASS"] = bool(r["t"] >= 2.4 and gain >= 2.4 and min(x[:h].mean(), x[h:].mean(), more.mean()) > 0 and r["sh1"] > r["base1"] and r["sh2"] > r["base2"])
    return r


def welch(a, b):
    return (a.mean() - b.mean()) / (a.var() / len(a) + b.var() / len(b)) ** 0.5


def five(folders):
    d = pd.concat([run.load_astral(f) for f in folders.split(",")]).drop_duplicates("t").sort_values("t")
    a, days, last = run.grid(d[d.t < pd.Timestamp("2024-01-01", tz="UTC")], 5, True)
    idx = pd.to_datetime(np.array(days))
    size, o = daily(a, last)[1], a[0][:, 0]
    out = {}
    for name, t in dict(S1=run.r1(a, last, 5), F4=run.trades(second_run.signals(a, last)["F4"], a[0], last)).items():
        k = t[:, 0].astype(int)
        for more in (0, 0.4e-4):
            g = np.zeros(len(idx))
            np.add.at(g, k, t[:, 2] - 2 * (np.maximum(0.01 / o[k], 0.6e-4) + more))
            out[name + ("+" if more else "")] = g * size
    return pd.DataFrame(out, idx), kinds(a, last, idx)


if __name__ == "__main__":
    src = dict(s.split("=") for s in sys.argv[1:])
    x, f = five(src.pop("SPY5"))
    ok = f.D1.notna() & x.S1.notna()
    x, f = x[ok], f[ok]
    rows = {}
    for k in ("D1", "D2", "D3", "D4", "D5"):
        m = f[k].astype(bool)
        on, off = x.S1[m], x.S1[~m]
        rows[k] = verdict(x.S1.where(m, 0), x["S1+"].where(m, 0), x.S1, welch(on, off)) | dict(share=m.mean() * 100, on_bp=on.mean() * 1e4, off_bp=off.mean() * 1e4)
    m = f.D1.astype(bool)
    y = x.S1.where(m, x.F4)
    rows["D6"] = verdict(y, x["S1+"].where(m, x["F4+"]), x.S1, T(y - x.S1)) | dict(share=m.mean() * 100, on_bp=x.S1[m].mean() * 1e4, off_bp=x.F4[~m].mean() * 1e4)
    nets, more, gaps = {}, {}, {}
    for n, folders in src.items():
        d = load(folders)
        a, days, last = run.grid(d[d.t < pd.Timestamp("2024-01-01", tz="UTC")], 30, True)
        g, _ = s1(a, days, last)
        c = np.maximum(0.01 / g.px, 0.6e-4)
        nets[n], more[n] = g.g - g.n * c, g.g - g.n * (c + 0.4e-4)
        gaps[n] = kinds(a, last, pd.to_datetime(np.array(days))).rel_gap
    N, G = pd.DataFrame(nets).dropna(), pd.DataFrame(gaps).dropna()
    N, G = N.loc[N.index.intersection(G.index)], G.loc[N.index.intersection(G.index)]
    w = np.eye(len(N.columns))[G[N.columns].to_numpy().argmax(1)]
    y, z = (N * w).sum(axis=1), (pd.DataFrame(more).loc[N.index] * w).sum(axis=1)
    rows["M1"] = verdict(y, z, N.SPY, T(y - N.SPY))
    pd.set_option("display.width", 250)
    print(pd.DataFrame(rows).to_string(float_format=lambda v: f"{v:.2f}"))
    print("M1 days in", dict(zip(N.columns, w.sum(0).astype(int))))
    print("news days", int((~f.D3.astype(bool)).sum()), "plain S1 t", round(T(x.S1), 2))
