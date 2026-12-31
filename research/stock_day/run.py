"""Open-to-close long-short baskets of large stocks. Rules: RULES.md."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LOOKBACK = 21
MIN_DOLLARS = 20e6


def load(folder: str) -> dict[str, pd.DataFrame]:
    cols: dict[str, dict[str, pd.Series]] = {
        k: {} for k in ("open", "high", "low", "close", "volume")
    }
    for f in sorted(Path(folder).glob("*.json")):
        try:
            r = json.loads(f.read_text())["chart"]["result"][0]
            quote = r["indicators"]["quote"][0]
            idx = pd.DatetimeIndex(
                pd.to_datetime(r["timestamp"], unit="s", utc=True)
            ).tz_convert("America/New_York")
        except (KeyError, TypeError, ValueError):
            continue
        for k in cols:
            s = pd.Series(
                quote[k], index=idx.normalize().tz_localize(None), dtype=float
            )
            cols[k][f.stem] = s[~s.index.duplicated()]
    return {k: pd.DataFrame(v).sort_index() for k, v in cols.items()}


def returns(
    px: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Day-session returns, overnight returns, and which stocks may be traded each day."""
    o, h, lo, c = (
        px[k].drop(columns="SPY", errors="ignore")
        for k in ("open", "high", "low", "close")
    )
    good = (o > 0) & (o <= h * 1.001) & (o >= lo * 0.999)
    day = (c / o - 1).where(good)
    night = (o / c.shift() - 1).where(good)
    day, night = day.where(day.abs() < 0.4), night.where(night.abs() < 0.4)
    dollars = (
        (c * px["volume"].drop(columns="SPY", errors="ignore"))
        .rolling(LOOKBACK)
        .mean()
        .shift()
    )
    return day, night, dollars >= MIN_DOLLARS


def scores(day: pd.DataFrame, night: pd.DataFrame) -> dict[str, pd.DataFrame]:
    t1 = day.rolling(LOOKBACK, min_periods=18).sum().shift()
    t2 = -night.rolling(LOOKBACK, min_periods=18).sum().shift()
    return {
        "M": t1.rank(axis=1, pct=True) + t2.rank(axis=1, pct=True),
        "T1": t1,
        "T2": t2,
        "G": -night,
    }


def baskets(
    score: pd.DataFrame, ok: pd.DataFrame, share: float = 0.1
) -> tuple[pd.DataFrame, pd.DataFrame]:
    rank = score.where(ok).rank(axis=1, pct=True)
    enough = rank.notna().sum(axis=1) >= 100
    return rank.gt(1 - share).where(enough, False), rank.le(share).where(enough, False)


def sides(score: pd.DataFrame, day: pd.DataFrame, ok: pd.DataFrame) -> pd.DataFrame:
    up, down = baskets(score, ok & day.notna())
    out = pd.DataFrame(
        {"long": day.where(up).mean(axis=1), "short": -day.where(down).mean(axis=1)}
    )
    out["market"] = day.where(ok).mean(axis=1)
    return out.dropna()


def line(name: str, r: pd.Series) -> str:
    years = r.groupby(r.index.year).sum()
    eq = (1 + r).cumprod()
    return (
        f"{name:22} {r.mean() * 1e4:+6.2f} bp/day  t {r.mean() / r.std() * len(r) ** 0.5:+6.2f}  Sharpe {r.mean() / r.std() * 252**0.5:+5.2f}"
        f"  years up {(years > 0).sum()}/{len(years)}  fall {(1 - eq / eq.cummax()).max():.1%}"
    )


if __name__ == "__main__":
    day, night, ok = returns(load(sys.argv[1]))
    for period in sys.argv[2:]:
        first, last = period.split("-")
        print(
            f"\n== {period}, median stocks {ok.loc[first:last].sum(axis=1).median():.0f}"
        )
        for name, score in scores(day, night).items():
            s = sides(score, day, ok).loc[first:last]
            gross = s["long"] + s["short"]
            print(line(f"{name} before costs", gross))
            for cost in (1.0, 1.5, 3.0):
                print(line(f"{name} at {cost} bp", gross - 4 * cost / 1e4))
            print(
                line(f"{name} long - market", s["long"] - s["market"]),
                "|",
                line("short + market", s["short"] + s["market"]),
            )
