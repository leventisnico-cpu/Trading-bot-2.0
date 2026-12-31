"""Rules A, B and C from RULES.md. Pure functions on price tables, no network."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

RISK = 0.005


def daily_range(d: pd.DataFrame, n: int = 14) -> pd.Series:
    prev = d.close.shift()
    tr = pd.concat([d.high - d.low, (d.high - prev).abs(), (d.low - prev).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def zscore(close: pd.Series, n: int = 20) -> pd.Series:
    return (close - close.rolling(n).mean()) / close.rolling(n).std()


def snap_back(d: pd.DataFrame, cost: float = 2.5e-4, slip: float = 0.5e-4) -> pd.DataFrame:
    """Rule A. Entry on the signal close; the stop can fill from the next day on."""
    z, a = zscore(d.close).to_numpy(), daily_range(d).to_numpy()
    o, h, lo, c = (d[k].to_numpy() for k in ("open", "high", "low", "close"))
    out, i, n = [], 0, len(d)
    while i < n - 1:
        if not (np.isfinite(z[i]) and np.isfinite(a[i])) or abs(z[i]) < 2:
            i += 1
            continue
        side, entry, risk = -int(np.sign(z[i])), c[i], 2 * a[i]
        stop = entry - side * risk
        for j in range(i + 1, n):
            if (lo[j] <= stop) if side > 0 else (h[j] >= stop):
                px = min(o[j], stop) if side > 0 else max(o[j], stop)
                pnl = side * (px - entry) - cost - slip
                break
            if side * z[j] >= 0 or j - i >= 10 or j == n - 1:
                pnl = side * (c[j] - entry) - cost
                break
        out.append((d.index[i], d.index[j], side, entry, pnl / risk))
        i = j
    return pd.DataFrame(out, columns=["opened", "closed", "side", "entry", "r"])


def breakout(h1: pd.DataFrame, day: pd.DataFrame, pip: float) -> pd.DataFrame:
    """Rule B on hourly bars; `day` only supplies the range of days already finished."""
    a = daily_range(day).shift(1)
    a.index = pd.DatetimeIndex(a.index).normalize()
    rng = a.reindex(h1.index.normalize(), method="ffill").to_numpy()
    top = h1.high.rolling(24).max().shift().to_numpy()
    bot = h1.low.rolling(24).min().shift().to_numpy()
    o, h, lo, c = (h1[k].to_numpy() for k in ("open", "high", "low", "close"))
    t, out, i, n = h1.index, [], 24, len(h1)
    while i < n - 1:
        side = 1 if c[i] > top[i] else -1 if c[i] < bot[i] else 0
        if not side or not np.isfinite(rng[i]):
            i += 1
            continue
        entry, risk = c[i], 0.25 * rng[i]
        stop, goal = entry - side * risk, entry + side * 3 * risk
        for j in range(i + 1, n):
            if (lo[j] <= stop) if side > 0 else (h[j] >= stop):
                px = min(o[j], stop) if side > 0 else max(o[j], stop)
                pnl = side * (px - entry) - 1.7 * pip
                break
            if (h[j] >= goal) if side > 0 else (lo[j] <= goal):
                pnl = 3 * risk - 1.2 * pip
                break
            if t[j] - t[i] >= pd.Timedelta(hours=36) or j == n - 1:
                pnl = side * (c[j] - entry) - 1.2 * pip
                break
        out.append((t[i], t[j], side, entry, pnl / risk))
        i = j
    return pd.DataFrame(out, columns=["opened", "closed", "side", "entry", "r"])


UNITS = (1, 1, 2, 2, 3, 4)


def layering(markets: dict[str, pd.DataFrame], unit: float = 0.4, halt: float | None = None,
             cost: float = 2.5e-4) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rule C. Returns daily account (closed-trade balance and true equity) and closed groups.

    Within one day, orders that add are filled before the day's exit is allowed, and a group
    opened or added to today cannot take profit until tomorrow.
    """
    days = sorted(set.intersection(*(set(d.index) for d in markets.values())))
    data = {m: (d.reindex(days), zscore(d.close).reindex(days), daily_range(d).reindex(days))
            for m, d in markets.items()}
    bal, book, acct, closed = 1.0, {}, [], []
    peak, stopped = 1.0, False
    for k, day in enumerate(days):
        open_pl = worst_pl = 0.0
        for m, (d, z, a) in data.items():
            row = d.iloc[k]
            g = book.get(m)
            if g:
                s, n0 = g["side"], len(g["px"])
                while len(g["px"]) < len(UNITS):
                    nxt = g["px"][-1] - s * 0.4 * g["a"]
                    if (row.low <= nxt) if s > 0 else (row.high >= nxt):
                        g["px"].append(nxt)
                    else:
                        break
                w = UNITS[: len(g["px"])]
                avg = float(np.dot(g["px"], w)) / sum(w)
                goal = avg + s * (0.35 * g["a"] + cost)
                if len(g["px"]) == n0 and ((row.high >= goal) if s > 0 else (row.low <= goal)):
                    gain = 0.35 * g["a"] / avg * sum(w) * g["size"]
                    bal += gain
                    closed.append((g["day"], day, m, s, len(w), gain))
                    del book[m]
                else:
                    expo = sum(w) * g["size"] / avg
                    open_pl += s * (row.close - avg) * expo
                    worst_pl += s * ((row.low if s > 0 else row.high) - avg) * expo
            elif not stopped and math.isfinite(z.iloc[k]) and math.isfinite(a.iloc[k]) and z.iloc[k]:
                book[m] = {"side": -int(np.sign(z.iloc[k])), "px": [row.close], "a": a.iloc[k],
                           "size": unit * max(bal + open_pl, 0), "day": day}
        eq = bal + open_pl
        peak = max(peak, eq)
        acct.append((day, bal, eq, bal + worst_pl))
        if bal + worst_pl <= 0:
            break
        if halt and eq <= peak * (1 - halt):
            for m, g in book.items():
                closed.append((g["day"], day, m, g["side"], len(g["px"]), float("nan")))
            bal, book, stopped = eq, {}, True
            break
    return (pd.DataFrame(acct, columns=["day", "balance", "equity", "worst"]).set_index("day"),
            pd.DataFrame(closed, columns=["opened", "closed", "market", "side", "layers", "gain"]))


def account(trades: pd.DataFrame, risk: float = RISK) -> pd.Series:
    t = trades.sort_values("closed")
    return (1 + risk * t.set_index("closed").r).cumprod()


def summary(trades: pd.DataFrame, risk: float = RISK) -> dict[str, float]:
    r = trades.r
    eq = account(trades, risk)
    top = np.maximum(eq.cummax(), 1.0)
    years = (trades.closed.max() - trades.opened.min()).days / 365.25
    return {"trades": len(r), "win_pct": 100 * (r > 0).mean(), "avg_r": r.mean(),
            "t": r.mean() / r.std(ddof=1) * math.sqrt(len(r)),
            "year_pct": 100 * (eq.iloc[-1] ** (1 / years) - 1), "max_fall_pct": 100 * (eq / top - 1).min()}


def month_calendar(balance: pd.Series, equity: pd.Series) -> pd.DataFrame:
    """Month returns the way AlphaLedger shows them (closed trades) next to the true ones."""
    def pct(s: pd.Series) -> pd.Series:
        m = s.resample("ME").last().ffill()
        return 100 * (m / m.shift(fill_value=s.iloc[0]) - 1)
    return pd.DataFrame({"closed_only": pct(balance), "true": pct(equity)})
