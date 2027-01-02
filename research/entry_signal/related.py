"""How related are the signals' daily results? python3 -m research.entry_signal.related STOCKS OTHER_STOCKS FUNDS TRADE_LISTS"""

from __future__ import annotations

import sys

import pandas as pd

from research.entry_signal.run import account, signals
from research.entry_signal.spy_run import sides

if __name__ == "__main__":
    big, other, funds, lists = sys.argv[1:5]
    got = {}
    s, day, spy = signals(big, funds)
    got.update({k: account(v, day, spy, 5.0) for k, v in s.items()})
    s, day2, spy2 = signals(other, funds)
    got["I other"] = account(s["I"], day2, spy2, 10.0)
    side, day3 = sides(big, funds)
    got.update({k: v * day3 for k, v in side.items()})
    for name, f in (("now, out 11:00", "BIG11"), ("version 3", "S1Q")):
        t = pd.read_csv(f"{lists}/{f}.csv")
        t["day"] = (
            pd.to_datetime(t["opened_utc"])
            .dt.tz_convert("America/New_York")
            .dt.normalize()
            .dt.tz_localize(None)
        )
        got[name] = t.groupby("day")["pnl_usd"].sum().reindex(spy.index).fillna(0) / 1e5
    print(pd.DataFrame(got).loc["2020":"2021"].corr().round(2).to_string())
    print(
        pd.DataFrame({k: v for k, v in got.items() if k[1:2] != " "})
        .loc["2022":]
        .corr()
        .round(2)
        .to_string()
    )
