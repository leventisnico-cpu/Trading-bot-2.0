"""Trader Drysdale's four VWAP setups. Rules: VWAP_WAVE_RULES.md.

python3 -m research.entry_signal.vwap_wave FILE.csv.gz FIRST LAST [SETUP ANCHOR OUT ...]
"""

from __future__ import annotations

import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from research.entry_signal.vwap_pullback import COLS, bands, clock_minutes

COST, BEYOND = 1.2, 3e-4
CLOCKS = {
    "11:00": (585, 650, 660),
    "15:55": (585, 930, 955),
}  # first entry, last entry, out
ANCHORS = {"9:30": 570, "4:00": 240}
SETUPS = ("D1", "D2", "D3", "D4")


def entries(d: np.ndarray, setup: str) -> list[tuple[int, int, float]]:
    """(bar after which to enter, side, stop) for every signal, using finished bars only."""
    o, h, lo, c = d[:, 0], d[:, 1], d[:, 2], d[:, 3]
    mid, sd = bands(d)
    where = np.where(c > mid + sd, 1, np.where(c < mid - sd, -1, 0))
    far = np.where(c > mid + 2 * sd, 1, np.where(c < mid - 2 * sd, -1, 0))
    found: list[tuple[int, int, float]] = []
    out_side = 0  # the side on which price was last accepted outside value
    armed, touch = 0, -1  # armed: the side to trade; touch: the bar of the first touch
    inside = 0  # closes in a row inside value
    for i in range(2, len(d)):
        if armed and touch < 0:
            line = _line(setup, armed, mid[i - 1], sd[i - 1])
            if (lo[i] <= line) if armed > 0 else (h[i] >= line):
                touch = i
        if touch >= 0:
            line = _line(setup, armed, mid[i], sd[i])
            if (c[i] - line) * armed > 0 and (c[i] - o[i]) * armed > 0:
                worst = lo[touch : i + 1].min() if armed > 0 else h[touch : i + 1].max()
                found.append((i, armed, worst * (1 - armed * BEYOND)))
                armed, touch = 0, -1
            elif i - touch >= 2:
                armed, touch = 0, -1
            if touch < 0 and setup in ("D3", "D4"):
                out_side = 0
        inside = inside + 1 if where[i] == 0 else 0
        accepted = (
            where[i]
            if where[i] and (where[i - 2 : i + 1] == where[i]).all() or far[i]
            else 0
        )
        if accepted:
            out_side = accepted
        if touch >= 0:
            continue
        if setup == "D1":
            if accepted:
                armed = accepted
            elif where[i] == -armed:
                armed = 0
        elif setup == "D2":
            # Either band can be tested next; the touch decides the side.
            if inside >= 3 and i + 1 < len(d):
                up = h[i + 1] >= mid[i] + sd[i]
                down = lo[i + 1] <= mid[i] - sd[i]
                if up and not down:
                    armed = -1
                elif down and not up:
                    armed = 1
                else:
                    armed = 0
            else:
                armed = 0
        elif where[i]:
            armed = 0
        elif out_side and inside >= (2 if setup == "D3" else 1):
            armed = -out_side if setup == "D3" else out_side
            # D4 needs price between the band and VWAP; once VWAP is crossed on a close, it is over.
            if setup == "D4" and (c[i] - mid[i]) * out_side <= 0:
                armed = out_side = 0
    return found


def _line(setup: str, side: int, mid: float, sd: float) -> float:
    if setup == "D1":
        return mid + side * sd
    return mid if setup == "D4" else mid - side * sd


def goals(setup: str, side: int, mid: np.ndarray, sd: np.ndarray) -> np.ndarray:
    if setup == "D1":
        return mid + side * 2 * sd
    return mid + side * sd if setup == "D4" else mid


def follow(
    f: np.ndarray,
    fm: np.ndarray,
    goal: np.ndarray,
    e: int,
    side: int,
    stop: float,
    out: int,
    half: bool,
) -> tuple[int, float]:
    """The bar of the exit and the gain a share, both halves together. Stop before target inside a minute."""
    price, left, gain = f[e, 0], 1.0, 0.0
    for j in range(e, len(f)):
        o, h, lo = f[j, :3]
        if fm[j] >= out or (o - stop) * side <= 0:
            return j, gain + left * (o - price) * side
        if (lo <= stop) if side > 0 else (h >= stop):
            return j, gain + left * (stop - price) * side
        if left == 1 and ((h >= goal[j]) if side > 0 else (lo <= goal[j])):
            fill = max(o, goal[j]) if side > 0 else min(o, goal[j])
            if not half:
                return j, (fill - price) * side
            left, gain, stop = 0.5, 0.5 * (fill - price) * side, price
    return len(f) - 1, gain + left * (f[-1, 3] - price) * side


def day_trades(
    d: np.ndarray,
    minute: np.ndarray,
    f: np.ndarray,
    fm: np.ndarray,
    setup: str,
    clock: tuple[int, int, int],
) -> list[tuple[int, int, float, float, float]]:
    """(minute, side, entry, gain a share, risk a share)."""
    mid, sd = bands(d)
    done = np.maximum(np.searchsorted(minute, fm - 5, side="right") - 1, 0)
    first, last, out = clock
    free, found = 0, []
    for i, side, stop in entries(d, setup):
        e = int(np.searchsorted(fm, minute[i] + 5))
        if e >= len(f) or e < free or not first <= fm[e] <= last + 4:
            continue
        price = f[e, 0]
        goal = goals(setup, side, mid, sd)[done]
        if (price - stop) * side <= 0 or (goal[e] - price) * side <= 0:
            continue
        end, gain = follow(f, fm, goal, e, side, stop, out, setup == "D1" and side > 0)
        found.append((int(fm[e]), side, price, gain, abs(price - stop)))
        free = end + 1
    return found


def bars(
    file: str, anchor: int, first: str, last: str
) -> list[tuple[pd.Timestamp, np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
    d = pd.read_csv(file)
    d.index = pd.DatetimeIndex(pd.to_datetime(d.pop("timestamp")))
    d = d[(d.index >= first) & (d.index < str(int(last) + 1)) & (d.volume > 0)]
    d = d[~d.index.duplicated()].sort_index()
    m = d.index.hour * 60 + d.index.minute
    d = d[(m >= anchor) & (m < 960)]
    how = {
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
    }
    five = dict(
        iter(
            d.groupby(d.index.floor("5min"))
            .agg(how)
            .pipe(lambda x: x.groupby(x.index.normalize()))
        )
    )
    got = []
    for day, g in d.groupby(d.index.normalize()):
        s = five[day]
        sm = clock_minutes(s, day)
        if (sm >= 570).sum() < 75:
            continue
        fm = clock_minutes(g, day)
        keep = fm >= 570
        got.append(
            (day, s[COLS].to_numpy(float), sm, g[COLS].to_numpy(float)[keep], fm[keep])
        )
    return got


def one(
    job: tuple[str, str, str, str, list[tuple[str, str]]],
) -> list[tuple[str, pd.DataFrame]]:
    file, anchor, first, last, wanted = job
    data = bars(file, ANCHORS[anchor], first, last)
    res = []
    for setup, out in wanted:
        rows = [
            (day, m, s, p, g / p * 1e4 - COST, (g - p * COST / 1e4) / r, r / p * 1e4)
            for day, *x in data
            for m, s, p, g, r in day_trades(*x, setup, CLOCKS[out])
        ]
        res.append(
            (
                f"{setup} from {anchor}, out {out}",
                pd.DataFrame(
                    rows,
                    columns=["day", "minute", "side", "entry", "bp", "r", "risk_bp"],
                ),
            )
        )
    return res


def line(name: str, t: pd.DataFrame) -> str:
    if len(t) < 5:
        return f"{name}: {len(t)} trades"
    d = t.groupby("day")["bp"].sum()
    years = t.groupby(t.day.dt.year)["bp"].sum()
    return (
        f"{name}: {len(t):6} trades, {t.bp.mean():+.2f} bp after costs ({t.bp.mean() + COST:+.2f} before), {t.r.mean():+.3f} R, t {d.mean() / d.std() * len(d) ** 0.5:+.2f}, "
        f"won {(t.bp > 0).mean():.0%}, longs {t.bp[t.side > 0].mean():+.2f}, shorts {t.bp[t.side < 0].mean():+.2f}, risk {t.risk_bp.median():.0f} bp, years up {(years > 0).sum()}/{len(years)}"
    )


if __name__ == "__main__":
    file, first, last, *pick = sys.argv[1:]
    todo = [tuple(pick[k : k + 3]) for k in range(0, len(pick), 3)] or [
        (s, a, o) for s in SETUPS for a in ANCHORS for o in CLOCKS
    ]
    jobs = [
        (file, a, first, last, [(s, o) for s, b, o in todo if b == a]) for a in ANCHORS
    ]
    with Pool(2) as pool:
        for res in pool.map(one, [j for j in jobs if j[4]]):
            for name, t in res:
                print(line(name, t))
