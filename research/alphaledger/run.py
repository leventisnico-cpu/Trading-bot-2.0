"""python3 -m research.alphaledger.run <price folder> <output folder>"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from . import prices, system


def show(name: str, t: pd.DataFrame) -> None:
    s = system.summary(t)
    print(f"{name:26s}" + "  ".join(f"{k} {v:.2f}" if k != "trades" else f"{k} {v}" for k, v in s.items()))


def main(src: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    crosses = ("AUDCAD", "NZDCAD", "AUDNZD", "NZDCHF")
    day = {m: prices.load(m, "1d", src) for m in (*crosses, "USDJPY", "EURUSD", "GBPUSD")}
    a = pd.concat([system.snap_back(day[m]).assign(market=m) for m in crosses], ignore_index=True)
    a.to_csv(out / "A_snap_back.csv", index=False)
    show("A all", a)
    show("A 2004-2014", a[a.opened < "2015"])
    show("A 2015-2026", a[a.opened >= "2015"])
    for m in crosses:
        show("A " + m, a[a.market == m])
    for m, pip in (("USDJPY", 0.01), ("EURUSD", 1e-4), ("GBPUSD", 1e-4)):
        b = system.breakout(prices.load(m, "1h", src), day[m], pip)
        b.to_csv(out / f"B_{m}.csv", index=False)
        show(f"B {m} all", b)
        show(f"B {m} to 2025-07", b[b.opened < "2025-08-01"])
        show(f"B {m} from 2025-08", b[b.opened >= "2025-08-01"])
    pair = {m: day[m] for m in ("AUDCAD", "NZDCAD")}
    for halt in (None, 0.10):
        acct, closed = system.layering(pair, halt=halt)
        tag = "C halt" if halt else "C no stop"
        print(tag, "from", acct.index[0].date(), "to", acct.index[-1].date(), "end equity", round(acct.equity.iloc[-1], 3),
              "worst fall %", round(100 * (acct.worst / acct.equity.cummax() - 1).min(), 1),
              "groups", len(closed), "won %", round(100 * (closed.gain > 0).mean(), 1))
        cal = system.month_calendar(acct.balance, acct.equity)
        print("   green months: closed view", round(100 * (cal.closed_only >= 0).mean()), "%  true", round(100 * (cal.true >= 0).mean()), "%")
        acct.to_csv(out / f"{tag.replace(' ', '_')}.csv")
    # the same copy started fresh every quarter, to see how often it ends an account within two years
    starts = pd.date_range("2004-03-31", "2024-12-31", freq="QE")
    ends = []
    for s in starts:
        # 40 earlier days only warm up the averages
        part = {m: d[(d.index >= s - pd.Timedelta(days=40)) & (d.index < s + pd.DateOffset(years=2))] for m, d in pair.items()}
        acct, _ = system.layering(part)
        ends.append((s.date(), acct.equity.iloc[-1] - 1, (acct.worst / acct.equity.cummax() - 1).min()))
    e = pd.DataFrame(ends, columns=["start", "gain", "fall"])
    e.to_csv(out / "C_two_year_starts.csv", index=False)
    print("two-year starts", len(e), "median gain %", round(100 * e.gain.median(), 1), "fell 8%+", round(100 * (e.fall <= -.08).mean()),
          "% fell 30%+", round(100 * (e.fall <= -.3).mean()), "% wiped out", round(100 * (e.fall <= -1).mean()), "%")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
