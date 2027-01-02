"""Runs the tests of RULES.md once. Usage: python quant_models/check.py /mnt/project-files/"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "quant_desk")]
import report
from quant_desk import formulas as f
from quant_models import models

USD = 190_000


def t_of(x):
    return x.mean() / x.std(ddof=1) * len(x) ** 0.5


def welch(a, b):
    return (a.mean() - b.mean()) / (a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)) ** 0.5


def garch_test(d, r, v, har):
    g = models.garch(r)[:-1]
    plain = lambda y: np.log(y) + r ** 2 / y
    ok = (d.index >= "2010-01-01") & np.isfinite(g) & np.isfinite(har)
    month = d.index[ok].strftime("%Y-%m")
    print(f"1 GARCH: {ok.sum()} days. Loss on the day's variance: GARCH {f.qlike(v, g)[ok].mean():.3f}, HAR with VIX {f.qlike(v, har)[ok].mean():.3f}")
    for name, a, b in (("day's variance", f.qlike(v, har), f.qlike(v, g)), ("plain squared moves", plain(har), plain(g))):
        gain = pd.Series((a - b)[ok]).groupby(month).mean()
        print(f"  {name}: GARCH better by {gain.mean():+.4f}, t {t_of(gain):+.2f}")
    return g


def split(name, x, wild):
    a, b = x[~wild], x[wild]
    print(f"  {name}: calm {len(a)} trades {USD * a.mean():+.0f} (won {100 * (a > 0).mean():.0f}%), wild {len(b)} trades {USD * b.mean():+.0f} (won {100 * (b > 0).mean():.0f}%), t of the difference {welch(a, b):+.2f}")


def inputs(big, d, har, p):
    at = d.index.get_indexer(big.day)
    assert (at > 0).all()
    c, o, sd = d.close.to_numpy(), d.open.to_numpy(), np.sqrt(har[at])
    s = np.where(big.side == "long", 1.0, -1.0)
    t = pd.to_datetime(big.opened_utc).dt.tz_convert(report.NY)
    vix = d.vix.to_numpy()
    back = lambda n: s * (c[at - 1] / c[at - 1 - n] - 1) / sd
    return np.column_stack([big.why_in == "Gap and go", s, t.dt.hour * 60 + t.dt.minute, s * (o[at] / c[at - 1] - 1) / sd, s * (big.entry / o[at] - 1) / sd,
                            back(1), back(5), back(20), sd, vix[at - 1], vix[at - 1] / vix[at - 2] - 1, p[at], big.day.dt.dayofweek]).astype(float)


def filter_test(big, x):
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    ret, day, won = big.ret.to_numpy(), big.day, big.ret.to_numpy() > 0
    kinds = {"trees": lambda: GradientBoostingClassifier(n_estimators=100, max_depth=2, learning_rate=0.05, subsample=0.5, min_samples_leaf=20, random_state=0),
             "straight line": lambda: make_pipeline(StandardScaler(), LogisticRegression())}
    for name, make in kinds.items():
        keep, chance = np.zeros(len(ret), bool), np.full(len(ret), np.nan)
        for i in range(200, len(ret), 50):
            use = np.arange(i, min(i + 50, len(ret)))
            learn = np.flatnonzero(day < day.iloc[i] - pd.tseries.offsets.BDay(1))
            win, loss = ret[learn][won[learn]].mean(), -ret[learn][~won[learn]].mean()
            chance[use] = make().fit(x[learn], won[learn]).predict_proba(x[use])[:, 1]
            keep[use] = chance[use] > loss / (win + loss)
        rest = np.arange(len(ret)) >= 200
        print(f"3 Filter, {name}: chance against outcome, correlation {np.corrcoef(chance[rest], won[rest])[0, 1]:+.3f}")
        for label, part in (("all", rest), ("before 2024", rest & (day < "2024").to_numpy()), ("since 2024", rest & (day >= "2024").to_numpy())):
            a, b = ret[part & keep], ret[part & ~keep]
            print(f"  {label}: every trade {USD * ret[part].mean():+.0f}; kept {len(a)}, {USD * a.mean():+.0f} each (won {100 * (a > 0).mean():.0f}%, t {t_of(a):+.2f}); skipped {len(b)}, {USD * b.mean():+.0f} each; t of the difference {welch(a, b):+.2f}")


def jump_test(big, sd):
    z = (big.ret / sd).to_numpy()
    old = (big.day < "2024").to_numpy()
    a, new = z[old], z[~old]
    m = models.Merton(a)
    w = np.exp(m.q)
    print(f"4 Jumps, in units of the day's forecast: {w[2]:.2f} jumps a trade, usual spread {w[1]:.2f}, jump {m.q[3]:+.2f} with spread {w[4]:.2f}")
    for chance in (0.05, 0.01):
        for name, loss in (("normal", 1.0 * -(a.mean() + a.std(ddof=1) * {0.05: -1.645, 0.01: -2.326}[chance])), ("jumps", m.loss(chance))):
            n = int((new < -loss).sum())
            print(f"  1 in {1 / chance:.0f}, {name}: loss {loss:.2f}; passed {n} times in {len(new)}, {chance * len(new):.1f} expected, p {binomtest(n, len(new), chance).pvalue:.2f}")


def blocks(big, d, runs=20000, size=10):
    day = d.index[(d.index >= "2020-01-01") & (d.index <= big.day.max())]
    x = big.groupby("day").ret.sum().reindex(day, fill_value=0).to_numpy() * 1.9
    rng = np.random.default_rng(1)
    for name, n in (("one by one", 1), (f"in runs of {size}", size)):
        first = rng.integers(0, len(x), (runs, -(-252 // n)))
        pick = x[(first[:, :, None] + np.arange(n)) % len(x)].reshape(runs, -1)[:, :252]
        e = np.cumprod(1 + pick, 1)
        best = np.maximum(np.maximum.accumulate(e, 1), 1)
        print(f"Monte Carlo, days drawn {name}: 6% fall within a year {100 * (e <= 0.94 * best).any(1).mean():.0f}%")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    d = report.daily(b=report.bars(root / "team"))
    v = f.day_variance(d.open, d.high, d.low, d.close, d.close.shift())[1:]
    d, r = d.iloc[1:], d.close.pct_change().to_numpy()[1:]
    har = f.har(v, d.vix)[:-1]
    garch_test(d, r, v, har)
    big, _ = report.past(root / "quant-research" / "replay-2020-2026")
    p = models.regimes(r)[:-1]
    at = d.index.get_indexer(big.day)
    wild = p[at] > 0.5
    print(f"2 Regimes: wild on {100 * (p[d.index >= '2020'] > 0.5).mean():.0f}% of days since 2020")
    new = (big.day >= "2024").to_numpy()
    x = big.ret.to_numpy()
    for name, part in (("all", new | True), ("2020-2023", ~new), ("2024-2026", new)):
        split(name, x[part], wild[part])
    filter_test(big, inputs(big, d, har, p))
    jump_test(big, np.sqrt(har[at]))
    blocks(big, d)
