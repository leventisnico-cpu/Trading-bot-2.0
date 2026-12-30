"""Test of the team's day rules. Usage: python3 team_run.py TEAM_CODE_FOLDER SPY_5M_FOLDER BTC_1M_FOLDER"""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, sys.argv[1])
import day
from run import load_astral, load_btc

A, Z = pd.Timestamp("2018-01-01", tz="UTC"), pd.Timestamp("2023-12-30", tz="UTC")
C = ["open", "high", "low", "close", "volume"]
s = load_astral(sys.argv[2]).set_index("t")[C].astype(float)
mi = day.clock("SPY", s.index)[1]
s = s[(mi >= 570) & (mi < 960)]
s = s[(s.index >= A - pd.Timedelta(days=40)) & (s.index < Z)]
b1 = load_btc(sys.argv[3]).set_index("t")[C]
b1 = b1[b1.index < Z]
b5 = b1.resample("5min").agg(dict(zip(C, ["first", "max", "min", "last", "sum"]))).dropna()
s.index.name = b1.index.name = b5.index.name = None
plan = day.decide({"SPY": s, "BTC-USD": b5}, day.FULL)
start = pd.Timestamp("2018-02-01", tz="UTC")
for name, mins in (("SPY", {"SPY": s}), ("BTC-USD", {"BTC-USD": b1}), ("both", {"SPY": s, "BTC-USD": b1})):
    day.STOP_AT = 9
    r = day.trade(plan, mins, start, 100000.0, day.FULL)
    t, e = pd.DataFrame(r["trades"]), r["days"]
    x = e.pct_change().fillna(e.iloc[0] / 1e5 - 1)
    T = lambda y: y.mean() / y.std() * len(y) ** 0.5
    size = t.qty * t.entry
    fall = 1 - e / np.maximum(e.cummax(), 1e5)
    hit = fall[fall >= 0.06]
    h = len(x) // 2
    print(f"\n{name}: {len(t)} trades, won {100 * (t.pnl > 0).mean():.0f}%, R after costs {t.r.mean():+.3f}, "
          f"before {(t.gross / (t.pnl / t.r)).mean():+.3f}")
    print(f"  bp a trade before costs {1e4 * (t.gross / size).mean():+.2f} (t {T(t.gross / size):.2f}), after {1e4 * (t.pnl / size).mean():+.2f}; "
          f"long {1e4 * (t.gross / size)[t.side > 0].mean():+.2f} short {1e4 * (t.gross / size)[t.side < 0].mean():+.2f}")
    print(f"  daily t after costs {T(x):.2f}, halves {x[:h].mean() * 1e4:+.2f} / {x[h:].mean() * 1e4:+.2f} bp a day, largest fall {100 * fall.max():.1f}%, "
          f"6% stop first on {hit.index[0].date() if len(hit) else 'never'}")
    print("  by year %:", (100 * ((1 + x).groupby(x.index.year).prod() - 1)).round(1).to_dict())
    print("  PASS" if T(x) >= 2.4 and x[:h].mean() > 0 and x[h:].mean() > 0 else "  FAILED")
# what each voter's votes were worth over the next hour, before costs, in bp
for m, b in (("SPY", s), ("BTC-USD", b5)):
    ahead = (b["close"].shift(-12) / b["close"] - 1).to_numpy()
    d = plan[m]
    print(m, "voters, bp over the next hour:", {v: round(1e4 * np.nanmean((d[v].to_numpy() * ahead)[d[v].to_numpy() != 0]), 2) for v in day.VOTERS})
