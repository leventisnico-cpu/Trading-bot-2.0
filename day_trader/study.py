"""python3 -m day_trader.study CACHE   Runs the three tests in RULES.md."""

import statistics as st
import sys

from . import data, signals


def summary(trades):
    by_day = {}
    for t in trades:
        by_day.setdefault(t.day, []).append(t)
    days = sorted(by_day)
    net = [st.mean(t.net_r for t in by_day[d]) for d in days]
    half = len(net) // 2
    out = {
        "trades": len(trades), "days": len(days),
        "gross_r": st.mean(t.gross_r for t in trades),
        "cost_r": st.mean(t.gross_r - t.net_r for t in trades),
        "net_r": st.mean(t.net_r for t in trades),
        "daily_mean_r": st.mean(net), "t": st.mean(net) / (st.stdev(net) / len(net) ** 0.5),
        "first_half": st.mean(net[:half]), "second_half": st.mean(net[half:]),
        "win_rate": sum(t.net_r > 0 for t in trades) / len(trades),
        "risk_pct": 100 * st.median(t.risk / t.entry for t in trades),
    }
    out["pass"] = out["daily_mean_r"] > 0 and out["t"] >= 2.4 and out["first_half"] > 0 and out["second_half"] > 0
    return out


def main(cache):
    symbols = data.universe()
    failed = data.fetch(symbols, cache)
    book = data.load(symbols, cache)
    days = sorted({d for s in book.values() for d in s if data.full_day(d)})[signals.WARMUP:]
    print("%d stocks (%d failed), %d sessions %s to %s" % (len(book), len(failed), len(days), days[0], days[-1]))
    for test in ("S1", "S2", "S3"):
        r = summary([t for d in days for t in signals.day_trades(book, d, test)])
        print(test, " ".join("%s=%s" % (k, round(v, 3) if isinstance(v, float) else v) for k, v in r.items()))


if __name__ == "__main__":
    main(sys.argv[1])
