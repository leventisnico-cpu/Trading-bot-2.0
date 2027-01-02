"""The gap fades decided before the open and filled in the opening auction. Rules: NEXT_RULES.md, part 3.

python3 -m research.entry_signal.before_open STOCK_FOLDER FUND_FOLDER EARLY_FOLDER
EARLY_FOLDER: hourly Yahoo files that include trading before the open.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from research.entry_signal.run import BACK, FUNDS, account, slope, tstat
from research.stock_day.run import load, returns

TIMES = {"9:29": 540, "9:00": 480}  # start of the hourly bar whose last price is used


def early(folder: str) -> dict[str, pd.DataFrame]:
    """Last price before each decision time, by day and stock."""
    got: dict[str, dict[str, pd.Series]] = {k: {} for k in TIMES}
    for f in sorted(Path(folder).glob("*.json")):
        try:
            r = json.loads(f.read_text())["chart"]["result"][0]
            close = np.asarray(r["indicators"]["quote"][0]["close"], dtype=float)
            idx = pd.DatetimeIndex(
                pd.to_datetime(r["timestamp"], unit="s", utc=True)
            ).tz_convert("America/New_York")
        except (KeyError, TypeError, ValueError):
            continue
        minute, days = idx.hour * 60 + idx.minute, idx.normalize().tz_localize(None)
        for k, m in TIMES.items():
            pick = np.asarray(minute == m)
            s = pd.Series(close[pick], days[pick]).dropna()
            got[k][f.stem] = s[~s.index.duplicated()]
    return {k: pd.DataFrame(v).sort_index() for k, v in got.items()}


def left_over_now(
    past: tuple[pd.DataFrame, pd.Series, pd.DataFrame],
    now: tuple[pd.DataFrame, pd.Series, pd.DataFrame],
) -> pd.DataFrame:
    """As run.left_over, but the day's own gap comes from `now`; loadings come from `past`, earlier days only."""
    n, s, f = (v.to_numpy() for v in past)
    n1, s1, f1 = (v.to_numpy() for v in now)
    out = np.full(n.shape, np.nan)
    for t in range(BACK, len(n)):
        w = slice(t - BACK, t)
        past_s = np.nan_to_num(s[w])
        use = np.flatnonzero((~np.isnan(n[w])).sum(axis=0) >= 100)
        ok = np.flatnonzero((~np.isnan(f[w])).all(axis=0) & ~np.isnan(f1[t]))
        if not len(use) or not len(ok) or np.isnan(s1[t]):
            continue
        y, x = n[w][:, use], f[w][:, ok]
        by, bx = slope(y, past_s), slope(x, past_s)
        ry = y - past_s[:, None] * by
        ry = np.nan_to_num(ry - np.nanmean(ry, axis=0))
        rx = x - past_s[:, None] * bx
        rx = rx - rx.mean(axis=0)
        corr = (ry.T @ rx) / np.sqrt((ry**2).sum(0)[:, None] * (rx**2).sum(0)[None, :])
        best = np.nan_to_num(corr, nan=-1).argmax(axis=1)
        load_f = (ry * rx[:, best]).sum(0) / (rx[:, best] ** 2).sum(0)
        out[t, use] = (
            n1[t, use] - by * s1[t] - load_f * (f1[t, ok][best] - bx[best] * s1[t])
        )
    return pd.DataFrame(out, past[0].index, past[0].columns)


def sides(
    gap: pd.DataFrame, usual_from: pd.DataFrame, ok: pd.DataFrame
) -> pd.DataFrame:
    """Against today's gap when it is 2 or more times the usual size of earlier official gaps."""
    z = gap / usual_from.rolling(63, min_periods=50).std().shift()
    return (-np.sign(z)).where((z.abs() >= 2) & ok, 0.0)


def main(stocks: str, funds: str, folder: str) -> None:
    px, fx = load(stocks), load(funds)
    px = {k: v.loc["2023":"2026-12-30"] for k, v in px.items()}  # type: ignore[misc]
    day, night, ok = returns(px)
    ok = ok & day.notna()
    spy_day = px["close"]["SPY"] / px["open"]["SPY"] - 1
    before, spy_before = px["close"].shift(), px["close"]["SPY"].shift()
    fo, fc = (fx[k].reindex(day.index)[FUNDS] for k in ("open", "close"))
    past = (night, px["open"]["SPY"] / spy_before - 1, fo / fc.shift() - 1)
    plain, sharp = night.sub(past[1], axis=0), left_over_now(past, past)
    at_open = {"X": sides(plain, plain, ok), "I": sides(sharp, sharp, ok)}
    print(
        f"X and I at 9:30 are for comparison only, they cannot be traded\n{'':8}",
        end="",
    )
    print("trades  bp before costs   t 5 bp   sum     t 10 bp  same trades as at 9:30")
    prices = early(folder)
    for when in ("9:30", *TIMES):
        if when == "9:30":
            side = at_open
        else:
            p = prices[when].reindex(day.index)
            g = p.reindex(columns=day.columns) / before[day.columns] - 1
            now = (
                g.where(g.abs() < 0.4),
                p["SPY"] / spy_before - 1,
                p.reindex(columns=FUNDS) / fc.shift() - 1,
            )
            side = {
                "X": sides(now[0].sub(now[1], axis=0), plain, ok),
                "I": sides(left_over_now(past, now), sharp, ok),
            }
        for name, s in side.items():
            s, d, m = (v.loc["2024-02-06":] for v in (s, day, spy_day))
            ex = (s * d.sub(m, axis=0)).where(s != 0)
            r5, r10 = account(s, d, m, 5.0), account(s, d, m, 10.0)
            base = at_open[name].loc["2024-02-06":]
            same = ((s != 0) & (s == base)).sum().sum() / max((s != 0).sum().sum(), 1)
            print(
                f"{name} {when} {int(ex.count().sum()):7} {np.nanmean(ex.to_numpy()) * 1e4:+8.1f} "
                f"(t {tstat(ex.mean(axis=1).dropna()):+.2f})  {tstat(r5):+.2f}  {r5.sum():+.1%}  {tstat(r10):+.2f}  {same:.0%}"
            )


if __name__ == "__main__":
    main(*sys.argv[1:4])
