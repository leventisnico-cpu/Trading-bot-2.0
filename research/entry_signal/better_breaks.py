"""Four ways to get more out of trading against failing breaks. Rules: FAILED_BREAK_RULES.md, second round.

python3 -m research.entry_signal.better_breaks pick SPY_MINUTES NASDAQ_MINUTES
python3 -m research.entry_signal.better_breaks judge SPY_MINUTES NASDAQ_MINUTES VARIANT
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from research.entry_signal.failed_breaks import (
    NOT_KNOWN,
    chosen,
    events,
    forecast,
    show,
)
from research.entry_signal.learned import line
from research.entry_signal.run import tstat
from research.entry_signal.sweeps import OUT, grid

GAIN, LOSS, BASE = 0.5, 0.25, 0.66
Market = tuple[dict[str, np.ndarray], pd.DatetimeIndex, np.ndarray]


def managed(a: dict[str, np.ndarray], t: pd.DataFrame) -> pd.Series:
    """Gain in bp with the target and the stop, in normal days from the entry, on 1-minute bars."""
    out = []
    for r in t.itertuples():
        e, s = a["open"][r.d, r.enter], r.side
        u = np.exp(r.unit)
        hi, lo = (s * (a[k][r.d, r.enter : OUT] / e - 1) for k in ("high", "low"))
        best, worst = np.maximum(hi, lo), np.minimum(hi, lo)
        opens = s * (a["open"][r.d, r.enter : OUT] / e - 1)
        stop, goal = worst <= -LOSS * u, best >= GAIN * u
        i = int(np.argmax(stop)) if stop.any() else OUT
        j = int(np.argmax(goal)) if goal.any() else OUT
        if i <= j and i < OUT:
            out.append(min(-LOSS * u, opens[i]))  # a jump through the stop fills worse
        elif j < OUT:
            out.append(GAIN * u)
        else:
            out.append(s * (a["open"][r.d, OUT] / e - 1))
    return pd.Series(np.array(out, dtype=float) * 1e4, t.index)


def alone(t: pd.DataFrame, days: pd.DatetimeIndex, other: Market) -> pd.Series:
    """True where the other market's bar has not closed beyond its own extreme of the day so far."""
    b, bdays, _ = other
    at = pd.Series(range(len(bdays)), bdays).reindex(days[t["d"]]).to_numpy()
    out = np.zeros(len(t), dtype=bool)
    for n, (d, enter, side) in enumerate(zip(at, t["enter"], t["side"], strict=True)):
        if np.isnan(d):
            continue
        s, start, d = -side, enter - 5, int(d)
        far = b["high"][d, :start].max() if s > 0 else b["low"][d, :start].min()
        out[n] = s * (b["close"][d, enter - 1] - far) <= 0
    return pd.Series(out, t.index)


def variant(
    name: str, t: pd.DataFrame, p: pd.Series, here: Market, other: Market
) -> pd.DataFrame:
    if name == "V3":
        ok = alone(t, here[1], other)
        # The bar for a strong forecast still comes from all breaks, so only the filter differs.
        q = p.dropna()
        bar = q.rolling(250).quantile(2 / 3).shift()
        good = q[(q > 0) & (q > bar) & ok.reindex(q.index)].index
        return t.loc[good].drop_duplicates("d")
    pick = chosen(t, p, 0.1 if name in ("V1", "V4") else 1 / 3).copy()
    if name in ("V2", "V4"):
        pick["gross"] = managed(here[0], pick)
        pick["net"] = pick["gross"] - pick["cost"]
    return pick


def breaks(m: Market) -> pd.DataFrame:
    t = events(m[0], m[2], "B")
    t["year"] = m[1].year.to_numpy()[t["d"]]
    return t


def learned_from(
    t: pd.DataFrame, new: pd.DataFrame, first: int, last: int
) -> pd.Series:
    """One model from `first` to `last` of SPY, used on other prices."""
    old = t[t.year.between(first, last)]
    y = (old["gross"] / 1e4 / np.exp(old["unit"])).clip(-3, 3)
    x, z = (q.drop(columns=NOT_KNOWN).to_numpy(dtype=float) for q in (old, new))
    return pd.Series(line(x, y.to_numpy(), z), new.index)


def main(what: str, spy: str, nasdaq: str, name: str) -> None:
    s, n = grid(spy), grid(nasdaq)
    t = breaks(s)
    if what == "pick":
        p = forecast(t, "line", 2019)
        for first in (2013, 2016):
            base = chosen(t, p)
            show(f"{first} now", base[base.year.between(first, 2019)])
            for v in ("V1", "V2", "V4") if first == 2013 else ("V3",):
                x = variant(v, t, p, s, n)
                show(f"{first} {v}", x[x.year.between(first, 2019)])
        return
    both = []
    if name != "V3":
        m = grid(spy, "2000")
        keep = m[1] < "2005"
        early = ({k: v[keep] for k, v in m[0].items()}, m[1][keep], m[2][keep])
        e = breaks(early)
        p = learned_from(t, e, 2005, 2019)
        show("2000-04 now", chosen(e, p))
        both.append(variant(name, e, p, early, n))
        show(f"2000-04 {name}", both[-1])
    q = breaks(n)
    q["cost"] = 1.0
    q["net"] = q["gross"] - q["cost"]
    p = pd.concat(
        [learned_from(t, q[q.year == y], 2005, y - 1) for y in range(2019, 2027)]
    )
    base = chosen(q, p)
    show("NDX now", base[base.year >= 2020])
    x = variant(name, q, p, n, s)
    both.append(x[x.year >= 2020])
    show(f"NDX {name}", both[-1])
    every = pd.concat(both)["net"]
    passed = all(b["net"].mean() > BASE for b in both) and tstat(every) >= 2
    print(
        f"both checks: {len(every)} trades, {every.mean():+.2f} bp, t {tstat(every):+.2f}: {'PASSED' if passed else 'FAILED'}"
    )
    p = forecast(t, "line", 2026)
    x = variant(name, t, p, s, n)
    show(f"SPY 20+ {name}", x[x.year >= 2020])


if __name__ == "__main__":
    main(
        sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else ""
    )
