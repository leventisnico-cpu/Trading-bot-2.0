"""Big gap fade on practice money, with an entry anyone could get: the price at 9:35.

python3 -m research.stock_day.practice DAILY_FOLDER FIVE_MINUTE_FOLDER OUT_FOLDER [FIRST_DAY]
Works out each finished day from real prices. It places no orders.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from research.stock_day.run import big_gaps, load

START = 100_000.0
EACH, TOTAL = (
    0.05,
    1.0,
)  # share of the account in one stock, and in all of them together
COST = 5.0  # bp of each position, there and back


def five_minute(folder: str) -> dict[str, pd.DataFrame]:
    """The price at 9:35 and at 15:55 (12:55 on short days) for every stock and day."""
    got: dict[str, pd.DataFrame] = {}
    for f in sorted(Path(folder).glob("*.json")):
        try:
            r = json.loads(f.read_text())["chart"]["result"][0]
            idx = pd.DatetimeIndex(
                pd.to_datetime(r["timestamp"], unit="s", utc=True)
            ).tz_convert("America/New_York")
            close = pd.Series(
                r["indicators"]["quote"][0]["close"], index=idx, dtype=float
            )
        except (KeyError, TypeError, ValueError):
            continue
        close = close[~close.index.duplicated()].between_time("09:30", "15:59").dropna()
        minute = close.index.hour * 60 + close.index.minute
        first = close[minute == 570]
        early = close[minute < 955]
        last = early.groupby(early.index.normalize()).last()
        first.index = first.index.normalize()
        got[f.stem] = (
            pd.DataFrame({"in": first, "out": last}).dropna().tz_localize(None)
        )
    return got


def trades(daily: str, minutes: str, first_day: str) -> pd.DataFrame:
    side, _ = big_gaps(
        {
            k: v.loc[v.index >= v.index[-1] - pd.Timedelta(days=260)]
            for k, v in load(daily).items()
        }
    )
    px = five_minute(minutes)
    rows = []
    for day in side.index[side.index >= first_day]:
        if day not in px["SPY"].index:
            continue
        spy = px["SPY"].loc[day]
        picks = [
            (s, v)
            for s, v in side.loc[day].items()
            if v and s in px and day in px[s].index
        ]
        for stock, v in picks:
            p = px[stock].loc[day]
            move = v * (p["out"] / p["in"] - 1)
            rows.append(
                {
                    "day": day.date(),
                    "stock": stock,
                    "side": "buy" if v > 0 else "short",
                    "in": p["in"],
                    "out": p["out"],
                    "move": move,
                }
            )
        net = sum(v for _, v in picks)
        if net:
            rows.append(
                {
                    "day": day.date(),
                    "stock": "SPY offset",
                    "side": "short" if net > 0 else "buy",
                    "in": spy["in"],
                    "out": spy["out"],
                    "move": -np.sign(net) * (spy["out"] / spy["in"] - 1),
                    "units": abs(net),
                }
            )
    t = pd.DataFrame(rows)
    t.attrs["days"] = [
        str(d.date())
        for d in px["SPY"].index
        if str(d.date()) >= first_day and d in side.index
    ]
    return t


def book(t: pd.DataFrame, start: float = START) -> tuple[pd.DataFrame, pd.DataFrame]:
    equity, days, out = start, [], []
    for day, g in t.groupby("day"):
        g = g.copy()
        stocks = g["stock"] != "SPY offset"
        weight = min(EACH, TOTAL / max(stocks.sum(), 1))
        units = (
            g.get("units", pd.Series(1.0, index=g.index))
            .fillna(1.0)
            .where(~stocks, 1.0)
        )
        g["dollars"] = equity * weight * units
        g["profit"] = g["dollars"] * (g["move"] - np.where(stocks, COST, 1.0) / 1e4)
        equity += g["profit"].sum()
        out.append(g)
        days.append(
            {
                "day": day,
                "trades": int(stocks.sum()),
                "won": int((g["profit"] > 0)[stocks].sum()),
                "profit": g["profit"].sum(),
                "account": equity,
            }
        )
    return pd.concat(out).drop(columns="units", errors="ignore"), pd.DataFrame(days)


if __name__ == "__main__":
    folder = Path(sys.argv[3])
    folder.mkdir(parents=True, exist_ok=True)
    t, d = book(
        trades(
            sys.argv[1], sys.argv[2], sys.argv[4] if len(sys.argv) > 4 else "2026-12-31"
        )
    )
    t.round(4).to_csv(folder / "trades.csv", index=False)
    d.round(2).to_csv(folder / "days.csv", index=False)
    r = d["profit"] / (d["account"] - d["profit"])
    eq = d["account"] / d["account"].cummax().clip(lower=START)
    print(
        f"{len(d)} days, {d.trades.sum()} trades, {d.won.sum() / d.trades.sum():.0%} won, ${d.profit.sum():+,.0f}, t {r.mean() / r.std() * len(r) ** 0.5:+.2f}"
    )
    print(
        f"days up {(d.profit > 0).mean():.0%}, average day ${d.profit.mean():+,.0f}, best ${d.profit.max():+,.0f}, worst ${d.profit.min():+,.0f}, largest fall {1 - eq.min():.1%}"
    )
    print(d.groupby(d["day"].astype(str).str[:7])["profit"].sum().round(0).to_string())
