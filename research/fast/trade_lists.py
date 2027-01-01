"""One csv of trades per strategy for the replays. Usage: python3 trade_lists.py FROM TO OUT_FOLDER CSV_FOLDER [CSV_FOLDER ...]"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import run
from final_run import with_s1

NAMES = dict(S1="Half-hourly breakaway (team version 2)", S1Q="Half-hourly breakaway, no quiet days (team version 3)", W1="Gap and go", W2="Gap reversal", W3="5-minute opening range",
             W4="30-minute opening range", W5="60-minute opening range", W6="First half hour sets the last", W7="Big move at 3:30 PM", W8="Big move at 2 PM", W9="Noon trend day",
             W10="EMA 9 and 20 cross", W11="Donchian 20-bar breakout", W12="Bollinger band fade", W13="RSI 14 fade", W14="MACD cross", W15="First-hour trend",
             W16="Breakaway after a narrow day", W17="Breakaway, 5-day RSI under 50", W18="Breakaway, Wednesday to Friday", W19="Bounce after a big fall", W20="Turnaround Tuesday",
             W21="Turn of the month", W22="Before the Fed", K1="Short: breakaway in a bear market", K2="Short: breakaway on wild days", K3="Short: gap down and go",
             K4="Short: break of yesterday's low", K5="Short: big fall at 2 PM", K6="Short: big fall at 3:30 PM", K7="Short: failed rally", K8="Short: day after a big fall",
             K9="Short: bear market rally", K10="Short: opening range breakdown", K11="Short: weak open", K12="Short: death cross", K13="Short: new lows in a wild market")
ACCOUNT = 100_000


def entries(w, last):
    """(day, side, entry bar, exit bar), the same fills as run.trades."""
    for d in range(len(last)):
        p, e = 0, 0
        for s in range(last[d]):
            x = 0 if s + 1 == last[d] else w[d, s]
            if x != p:
                if p:
                    yield d, p, e, s + 1
                p, e = x, s + 1


if __name__ == "__main__":
    start, end, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    d = pd.concat([run.load_astral(f) for f in sys.argv[4:]]).drop_duplicates("t").sort_values("t")
    a, days, last = run.grid(d[d.t < pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)], 5, True)
    idx = pd.DatetimeIndex(pd.to_datetime(np.array(days)))
    want, unit = with_s1(a, last, idx)
    o = a[0]
    opens = (idx + pd.Timedelta(minutes=570)).tz_localize("America/New_York").tz_convert("UTC")
    out.mkdir(parents=True, exist_ok=True)
    total = []
    for k, name in NAMES.items():
        t = list(entries(want[k], last))
        same = run.trades(want[k], o, last)
        assert len(t) == len(same) and all(abs(p * (o[d, x] / o[d, e] - 1) - r[2]) < 1e-12 for (d, p, e, x), r in zip(t, same))
        rows = []
        for d, p, e, x in t:
            if not (pd.Timestamp(start) <= idx[d] <= pd.Timestamp(end)) or not unit[d] > 0:
                continue
            en, ex = o[d, e], o[d, x]
            q = int(ACCOUNT * min(0.5, 0.0025 / unit[d]) / en)
            cost = 2 * q * max(0.01, 0.6e-4 * en)
            z = lambda s: (opens[d] + pd.Timedelta(minutes=5 * int(s))).strftime("%Y-%m-%dT%H:%M:%SZ")
            rows.append(dict(opened_utc=z(e), closed_utc=z(x), market="SPY", side="long" if p > 0 else "short", qty=q, entry=round(en, 2), stop="", exit=round(ex, 2),
                             pnl_usd=round(p * q * (ex - en) - cost, 2), why_in=name, why_out="the day ends" if x == last[d] else "the strategy's exit signal"))
        f = pd.DataFrame(rows)
        f.to_csv(out / f"{k}.csv", index=False)
        y = f.groupby(f.opened_utc.str[:4]).pnl_usd.sum().round(0).astype(int)
        total.append(dict(file=f"{k}.csv", strategy=name, trades=len(f), won_pct=round((f.pnl_usd > 0).mean() * 100), total_usd=round(f.pnl_usd.sum()), **{str(i): y.get(str(i), 0) for i in range(2020, 2027)}))
    s = pd.DataFrame(total)
    s.to_csv(out / "summary.csv", index=False)
    print(s.to_string())
