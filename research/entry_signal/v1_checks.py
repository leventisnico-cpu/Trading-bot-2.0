"""Checks on V1 after it passed. Describes, decides nothing. Results: FAILED_BREAK_RULES.md.

python3 -m research.entry_signal.v1_checks SPY_MINUTES NASDAQ_MINUTES
"""

import sys

import pandas as pd

from research.entry_signal import better_breaks as g
from research.entry_signal import failed_breaks as f
from research.entry_signal.monte_carlo import summary
from research.entry_signal.run import tstat
from research.entry_signal.sweeps import grid, trades

S = sys.argv[1]
s = grid(S)
n = grid(sys.argv[2])
t = g.breaks(s)
m = grid(S, "2000")
k = m[1] < "2005"
e0 = ({a: v[k] for a, v in m[0].items()}, m[1][k], m[2][k])
e = g.breaks(e0)
A = f.chosen(e, g.learned_from(t, e, 2005, 2019), 0.1)
P = f.forecast(t, "line", 2026)
T = f.chosen(t, P, 0.1)
T = T[T.year >= 2013]
q = g.breaks(n)
q["cost"] = 1.0
q["net"] = q.gross - 1
N = f.chosen(
    q,
    pd.concat(
        [g.learned_from(t, q[q.year == y], 2005, y - 1) for y in range(2019, 2027)]
    ),
    0.1,
)
N = N[N.year >= 2020]


def late(mk, x, d):
    a = mk[0]
    i = x.d.to_numpy()
    en = x.enter.to_numpy() + d
    return x.side * (a["open"][i, 90] / a["open"][i, en] - 1) * 1e4 - x.cost


for nm, mk, x in (
    ("2000-04", e0, A),
    ("SPY13-19", s, T[T.year < 2020]),
    ("SPY20+", s, T[T.year >= 2020]),
    ("NDX20+", n, N),
):
    o = x.net.sort_values()
    print(
        nm,
        len(x),
        "net %.2f t %.2f" % (x.net.mean(), tstat(x.net)),
        "| 1,2 min late",
        [round(late(mk, x, d).mean(), 2) for d in (1, 2)],
        "| double cost %.2f" % (x.net - x.cost).mean(),
        "| no best 5 %.2f, no worst/best 1%% %.2f"
        % (o[:-5].mean(), o[int(len(o) * 0.01) : len(o) - int(len(o) * 0.01)].mean()),
        "| sd %.0f worst %.0f" % (x.net.std(), x.net.min()),
        "| long %d %.1f short %d %.1f"
        % (
            (x.side > 0).sum(),
            x.net[x.side > 0].mean(),
            (x.side < 0).sum(),
            x.net[x.side < 0].mean(),
        ),
    )
    print("   ", {y: (len(v), round(v.mean(), 1)) for y, v in x.groupby("year").net})
al = pd.concat([A.net, T.net])
print("SPY all", len(al), al.mean().round(2), tstat(al))
u = pd.concat([A.net, T.net[T.year >= 2020]])
print("SPY not used for picking V1", len(u), u.mean().round(2), tstat(u))
sd = set(s[1][T[T.year >= 2020].d])
nd = set(n[1][N.d])
print("same days SPY/NDX", len(sd & nd), len(sd), len(nd))
b = trades(s[0], s[2], "now")
D = len(s[1])
idx = [i for i in range(D) if s[1][i].year >= 2020]
r = T.set_index("d").net.reindex(idx, fill_value=0.0)
w = b.groupby("d").net.sum().reindex(idx, fill_value=0.0)
both = (r != 0) & (w != 0)
print(
    "corr with breakaway",
    round(r.corr(w), 2),
    "both days",
    both.sum(),
    "same-day corr",
    round(r[both].corr(w[both]), 2),
)
W = T[T.year >= 2020].net * 19
print(
    "usd/trade at 190k: avg %.0f win %.0f loss %.0f"
    % (W.mean(), W[W > 0].mean(), W[W <= 0].mean()),
    "per yr",
    len(W) / 6.27,
)
early = A.set_index("d").net.reindex(range(len(e0[1])), fill_value=0.0)
for lab, x in (
    ("SPY 2020+", r),
    ("SPY 2000-04 and 2020+", pd.concat([early, r]).reset_index(drop=True)),
):
    x = x / 1e4 * 1.9
    for l2, y in ((lab, x), (lab + " no edge", x - x.mean())):
        print(l2, {k: round(float(v), 2) for k, v in summary(y).items()})
