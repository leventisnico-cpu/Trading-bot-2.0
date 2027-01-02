"""Learn what a failing breakout looks like and trade against it. Rules: FAILED_BREAK_RULES.md.

python3 -m research.entry_signal.failed_breaks MINUTE_FILE LAST_YEAR [MOMENT-MODEL ...]

Needs scikit-learn for the tree model, which the trading code does not use.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from research.entry_signal.learned import KEEP, MODELS
from research.entry_signal.run import tstat
from research.entry_signal.sweeps import CENT, DAYS, OUT, grid, lines

LATEST = 75  # no entry after 10:45
KINDS = ("yesterday", "preopen", "first15", "line")


def usual(x: np.ndarray) -> np.ndarray:
    """Average of the 14 days before, by time of day."""
    return pd.DataFrame(x).shift().rolling(DAYS).mean().to_numpy()


def events(a: dict[str, np.ndarray], pre: np.ndarray, moment: str) -> pd.DataFrame:
    """Every break (B) or snap-back (S) with what was known then, and the reversal's gain to 11:00."""
    x = lines(a)
    n = OUT // 5
    c, unit, before = x["five"], x["unit"], x["before"]
    hi = a["high"][:, :OUT].reshape(-1, n, 5).max(axis=2)
    lo = a["low"][:, :OUT].reshape(-1, n, 5).min(axis=2)
    vol = a["volume"][:, :OUT].reshape(-1, n, 5).sum(axis=2)
    typical = (hi + lo + c) / 3 * vol
    vwap = np.cumsum(typical, axis=1) / np.maximum(np.cumsum(vol, axis=1), 1)
    o = a["open"][:, 0]
    top = np.maximum.accumulate(hi, axis=1)
    bottom = np.minimum.accumulate(lo, axis=1)
    wide = (top - bottom) / o[:, None]
    v1 = np.log(np.maximum(vol, 1) / usual(vol))
    three = pd.DataFrame(vol).T.rolling(3, min_periods=1).sum().T.to_numpy()
    v3, span = np.log(np.maximum(three, 1) / usual(three)), np.log(wide / usual(wide))
    last = pd.Series(a["close"][:, -1])
    day1 = last.pct_change().shift().to_numpy() / unit
    day5 = last.pct_change(5).shift().to_numpy() / unit
    rows = []
    for d in range(DAYS + 1, len(o)):
        if not unit[d] > 0:
            continue
        for s in (1, -1):
            far, y = (
                (hi[d], a["high"][d - 1].max())
                if s > 0
                else (lo[d], a["low"][d - 1].min())
            )
            first = far[:3].max() if s > 0 else far[:3].min()
            level = np.stack(
                [
                    np.full(n, y),
                    np.full(n, pre[d, 0 if s > 0 else 1]),
                    np.r_[np.full(3, np.nan), np.full(n - 3, first)],
                    x["up" if s > 0 else "down"][d],
                ]
            )
            over = s * (c[d] - level) > 0  # level by bar
            poke = s * (far - level) > 0
            seen = 0
            for b in range(1, LATEST // 5):
                was = s * (c[d, b - 1] - level[:, b]) > 0
                if moment == "B":
                    hit = over[:, b] & ~was
                else:
                    old = s * (c[d, max(b - 4, 0) : b, None] - level[:, b]) > 0
                    hit = ~over[:, b] & (poke[:, b] | was) & ~old.all(axis=0)
                hit &= ~np.isnan(level[:, b])
                if not hit.any():
                    continue
                # The outermost of the levels broken by this bar.
                use = np.flatnonzero(hit)
                k = use[np.argmax(s * level[use, b])]
                lv, u, w = level[k, b], unit[d] * o[d], slice(max(b - 3, 0), b + 1)
                size = max(hi[d, b] - lo[d, b], 1e-9)
                at = (b + 1) * 5
                enter, leave = a["open"][d, at], a["open"][d, OUT]
                row = {
                    "d": d,
                    "side": -s,
                    "enter": at,
                    "beyond": np.max(s * (far[w] - lv)) / u,
                    "close": s * (c[d, b] - lv) / u,
                    "place": (c[d, b] - lo[d, b]) / size * s + (s < 0),
                    "body": s * (c[d, b] - c[d, b - 1]) / u,
                    "bars": float((s * (c[d, w] - lv) > 0).sum()),
                    "vol1": v1[d, b],
                    "vol3": v3[d, b],
                    "time": float(at),
                    "gap": s * (o[d] - before[d]) / u,
                    "since": s * (c[d, b] - o[d]) / u,
                    "average": s * (c[d, b] - vwap[d, b]) / u,
                    "range": span[d, b],
                    "unit": np.log(unit[d]),
                    "day1": s * day1[d],
                    "day5": s * day5[d],
                    "preopen_range": (pre[d, 0] - pre[d, 1]) / u,
                    "up": float(s > 0),
                    "levels": float(hit.sum()),
                    "earlier": float(seen),
                    "gross": -s * (leave / enter - 1) * 1e4,
                    "cost": 2 * CENT / enter * 1e4,
                }
                row.update({f"is_{q}": float(hit[i]) for i, q in enumerate(KINDS)})
                rows.append(row)
                seen += 1
    t = pd.DataFrame(rows).sort_values(["d", "enter", "side"], kind="stable")
    t["net"] = t["gross"] - t["cost"]
    return t.replace([np.inf, -np.inf], np.nan).reset_index(drop=True)


NOT_KNOWN = ["d", "side", "enter", "gross", "cost", "net", "year"]


def forecast(t: pd.DataFrame, model: str, last: int) -> pd.Series:
    """Forecast gain in normal days for 2012 on, each year learned from all earlier years."""
    x = t.drop(columns=NOT_KNOWN).to_numpy(dtype=float)
    y = (t["gross"] / 1e4 / np.exp(t["unit"])).clip(-3, 3).to_numpy()
    out = pd.Series(np.nan, t.index)
    for year in range(2012, last + 1):
        old, new = (t["year"] < year).to_numpy(), (t["year"] == year).to_numpy()
        if new.any():
            out[new] = MODELS[model](x[old], y[old], x[new])
    return out


def chosen(t: pd.DataFrame, p: pd.Series, top: float = 1 / 3) -> pd.DataFrame:
    """The day's first break with a forecast above zero and in the top share of the 250 before it."""
    q = p.dropna()
    bar = q.rolling(KEEP).quantile(1 - top).shift()
    good = q[(q > 0) & (q > bar)].index
    return t.loc[good].drop_duplicates("d")


def show(name: str, t: pd.DataFrame) -> None:
    years = t.groupby("year")["net"].sum()
    print(
        f"{name:8} {len(t):5} trades, won {(t.net > 0).mean():.0%}, {t.gross.mean():+.2f} bp before, {t.net.mean():+.2f} after, "
        f"t {tstat(t.net):+.2f}; up in {(years > 0).sum()} of {len(years)} years"
    )


def pattern(t: pd.DataFrame, first: int, last: int) -> pd.Series:
    """t value of each input's difference between breaks that failed and breaks that ran."""
    t = t[t.year.between(first, last)]
    z = t.drop(columns=NOT_KNOWN)
    a, b = z[t.gross > 0], z[t.gross <= 0]
    return (a.mean() - b.mean()) / (a.var() / a.count() + b.var() / b.count()) ** 0.5


def main(file: str, last: int, only: list[str]) -> None:
    a, days, pre = grid(file)
    keep = days.year <= last
    a, pre = {k: v[keep] for k, v in a.items()}, pre[keep]
    begin = 2020 if last > 2019 else 2013
    for moment in ("B", "S"):
        t = events(a, pre, moment)
        t["year"] = days.year.to_numpy()[t["d"]]
        if only and not any(k.startswith(moment) for k in only):
            continue
        late = t[t.year >= begin]
        print(
            f"{moment}: {len(t)} events, {len(late)} from {begin} on, the reversal gained in {(late.gross > 0).mean():.0%}"
        )
        if not only:
            show(f"{moment}0", late.drop_duplicates("d"))
            p = pd.DataFrame(
                {"learned": pattern(t, 2005, 2012), "later": pattern(t, 2013, 2019)}
            )
            print(p[p.learned.abs() >= 2].round(1).to_string())
        for model in MODELS:
            if only and f"{moment}-{model}" not in only:
                continue
            p = forecast(t, model, last)
            pick = chosen(t, p)
            show(f"{moment}-{model}", pick[pick.year >= begin])
            part = pd.DataFrame({"p": p, "y": t.gross, "year": t.year}).dropna()
            part = part[part.year >= begin]
            print(
                f"         forecast against result: correlation {part.p.corr(part.y):+.3f}"
            )


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3:])
