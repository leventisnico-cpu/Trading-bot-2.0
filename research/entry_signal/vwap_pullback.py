"""Nico's VWAP pullback. Rules: VWAP_RULES.md.

python3 -m research.entry_signal.vwap_pullback minutes FILE.csv.gz [TRADES_OUT.csv]
python3 -m research.entry_signal.vwap_pullback recent FOLDER_OF_YAHOO_5M SPY QQQ NQ=F
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd

COLS = ["open", "high", "low", "close", "volume"]
Days = dict[pd.Timestamp, pd.DataFrame]


class Trade(NamedTuple):
    bar: int
    side: int
    entry: float
    gain: float  # per share, both halves together
    risk: float
    why: str


class Clock(NamedTuple):
    """Minutes after midnight: first and last bar that may be entered, and when everything is closed."""

    first: int
    last: int
    out: int


SPANS = {"N1 out by 11:00": Clock(570, 650, 660), "N2 all day": Clock(570, 930, 955)}


def bands(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """VWAP of OHLC4 and one volume-weighted standard deviation, after each bar."""
    price, v = d[:, :4].mean(axis=1), d[:, 4]
    price0 = price[0]  # subtracted to keep the squares small
    p, total = price - price0, v.cumsum()
    mid = (p * v).cumsum() / total
    return mid + price0, np.sqrt(np.maximum((p**2 * v).cumsum() / total - mid**2, 0))


def day_trades(
    d: np.ndarray,
    minute: np.ndarray,
    clock: Clock,
    fine: np.ndarray | None = None,
    fine_minute: np.ndarray | None = None,
    hopeful: bool = False,
) -> list[Trade]:
    """Signals come from finished 5-minute bars. Fills are followed on the fine bars (1 minute) when given.

    hopeful: when a bar holds both stop and target, count the target. Only to see how much that guess matters.
    """
    mid, sd = bands(d)
    f = d if fine is None else fine
    fm = minute if fine_minute is None else fine_minute
    # The last 5-minute bar that is finished when each fine bar starts.
    done = np.searchsorted(minute, fm - 5, side="right") - 1
    found: list[Trade] = []
    ready, since, seen, i = 0, 2, 1, 0
    while i < len(f) and fm[i] < clock.out:
        k = done[i]
        if not ready and k > seen and k - 1 >= since:
            for side in (1, -1):
                if all((d[j, 3] - mid[j]) * side > sd[j] for j in (k - 1, k)):
                    ready = side
        seen = max(seen, k)
        if ready:
            # The order waits at the band of the last finished 5-minute bar.
            edge = mid[k] + ready * sd[k]
            if (f[i, 2] <= edge) if ready > 0 else (f[i, 1] >= edge):
                side, ready, since = ready, 0, k + 2
                if clock.first <= fm[i] <= clock.last + 4:
                    price = min(f[i, 0], edge) if side > 0 else max(f[i, 0], edge)
                    stop = edge - side * sd[k] * 2 / 3
                    if (price - stop) * side > 0:
                        goal = mid + side * 2 * sd
                        end, gain, why = leave(
                            f,
                            fm,
                            goal[np.maximum(done, 0)],
                            i,
                            side,
                            price,
                            stop,
                            clock.out,
                            hopeful,
                        )
                        found.append(
                            Trade(i, side, price, gain, abs(price - stop), why)
                        )
                        since = done[end] + 2
                        i = end
        i += 1
    return found


def leave(
    f: np.ndarray,
    fm: np.ndarray,
    goals: np.ndarray,
    e: int,
    side: int,
    price: float,
    stop: float,
    out: int,
    hopeful: bool,
) -> tuple[int, float, str]:
    """The bar of the exit, the gain a share, and why."""
    left, gain = 1.0, 0.0
    for j in range(e, len(f)):
        o, h, lo = f[j, :3]
        if fm[j] >= out:
            return (
                j,
                gain + left * (o - price) * side,
                "time" if left == 1 else "half, time",
            )
        why = "stop" if left == 1 else "half, stop"
        if j > e and (o - stop) * side <= 0:
            return j, gain + left * (o - price) * side, why
        stopped = (lo <= stop) if side > 0 else (h >= stop)
        reached = (
            left == 1 and j > e and ((h >= goals[j]) if side > 0 else (lo <= goals[j]))
        )
        if stopped and not (reached and hopeful):
            return j, gain + left * (stop - price) * side, why
        if reached:
            fill = max(o, goals[j]) if side > 0 else min(o, goals[j])
            if side < 0:
                return j, (fill - price) * side, "target"
            left, gain, stop = 0.5, 0.5 * (fill - price), price
    return len(f) - 1, gain + left * (f[-1, 3] - price) * side, "time"


def minutes(file: str) -> tuple[Days, Days]:
    """Five-minute bars for the signals and one-minute bars for the fills."""
    d = pd.read_csv(file)
    d.index = pd.DatetimeIndex(pd.to_datetime(d.pop("timestamp")))
    d = d[~d.index.duplicated()].sort_index().between_time("09:30", "15:59")
    how = {
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
    }
    five = d.groupby(d.index.floor("5min")).agg(how)
    five = five[five.volume > 0]
    days = {k: g for k, g in five.groupby(five.index.normalize()) if len(g) >= 75}
    return days, dict(iter(d.groupby(d.index.normalize())))


def yahoo(file: Path) -> Days:
    r = json.loads(file.read_text())["chart"]["result"][0]
    q = pd.DataFrame(r["indicators"]["quote"][0])[COLS].astype(float)
    q.index = (
        pd.DatetimeIndex(pd.to_datetime(r["timestamp"], unit="s", utc=True))
        .tz_convert("America/New_York")
        .tz_localize(None)
    )
    q = q.dropna()
    q = q[q.volume > 0]
    if "=F" in file.stem:  # the futures day starts at 18:00 the evening before
        day = (q.index + pd.Timedelta(hours=6)).normalize()
    else:
        q = q.between_time("09:30", "15:59")
        day = q.index.normalize()
    return {k: g for k, g in q.groupby(day) if len(g) >= 75 and g.index[-1].hour >= 15}


def clock_minutes(g: pd.DataFrame, day: pd.Timestamp) -> np.ndarray:
    """Minutes after midnight of the trading day; the evening before is negative."""
    return np.asarray(g.index.hour * 60 + g.index.minute) - 1440 * np.asarray(
        g.index.normalize() < day
    )


def run(
    days: Days,
    clock: Clock,
    cost: float,
    fine: Days | None = None,
    hopeful: bool = False,
) -> pd.DataFrame:
    rows = []
    for day, g in days.items():
        f = g if fine is None else fine[day]
        fm = clock_minutes(f, day)
        for t in day_trades(
            g[COLS].to_numpy(float),
            clock_minutes(g, day),
            clock,
            f[COLS].to_numpy(float),
            fm,
            hopeful,
        ):
            bp = t.gain / t.entry * 1e4 - cost
            risk = t.risk / t.entry * 1e4
            rows.append((day, fm[t.bar], t.side, t.entry, bp, bp / risk, risk, t.why))
    return pd.DataFrame(
        rows, columns=["day", "minute", "side", "entry", "bp", "r", "risk_bp", "why"]
    )


def show(name: str, t: pd.DataFrame, cost: float) -> None:
    if len(t) < 5:
        print(name, len(t), "trades")
        return
    d = t.groupby("day")["bp"].sum()
    longs, shorts = t.bp[t.side > 0], t.bp[t.side < 0]
    print(
        f"{name}: {len(t)} trades, {t.bp.mean():+.2f} bp after costs ({t.bp.mean() + cost:+.2f} before), {t.r.mean():+.3f} R, "
        f"t {d.mean() / d.std() * len(d) ** 0.5:+.2f}, won {(t.bp > 0).mean():.0%}, longs {longs.mean():+.2f} ({len(longs)}), "
        f"shorts {shorts.mean():+.2f} ({len(shorts)}), middle risk {t.risk_bp.median():.0f} bp"
    )


if __name__ == "__main__":
    if sys.argv[1] == "minutes":
        five, one = minutes(sys.argv[2])
        got = {k: v for k, v in five.items() if k.year >= 2005}
        print(len(got), "days", min(got).date(), max(got).date())
        for name, clock in SPANS.items():
            t = run(got, clock, 1.2, one)
            show(f"SPY {name}", t, 1.2)
            for a, b in (("2005", "2014"), ("2015", "2025"), ("2022", "2025")):
                show(f"  {a}-{b}", t[(t.day >= a) & (t.day <= f"{b}-12-31")], 1.2)
            show(
                "  luckiest order inside each minute",
                run(got, clock, 1.2, one, True),
                1.2,
            )
            print("  exits:", t.why.value_counts(normalize=True).round(2).to_dict())
            if name.startswith("N1") and len(sys.argv) > 3:
                t.to_csv(sys.argv[3], index=False)
    else:
        for stock in sys.argv[3:]:
            got = yahoo(Path(sys.argv[2]) / f"{stock}.json")
            show(
                f"{stock} last {len(got)} days, N1",
                run(got, SPANS["N1 out by 11:00"], 1.2),
                1.2,
            )
