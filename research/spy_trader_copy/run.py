"""Quarter-pullback copy of a public S&P 500 day trader. Rules: RULES.md."""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

COST = 0.01  # dollars a share, each side


def load(paths: list[str]) -> pd.DataFrame:
    d = pd.concat([pd.read_csv(p) for p in paths]).drop_duplicates("timestamp")
    d.index = pd.DatetimeIndex(pd.to_datetime(d["timestamp"], utc=True)).tz_convert(
        "America/New_York"
    )
    return d.drop(columns="timestamp").sort_index().between_time("09:30", "15:59")


def trade_day(bars: pd.DataFrame, prev_close: float, normal: float) -> list[dict]:
    o, h, lo, c = (bars[k].to_numpy() for k in ("open", "high", "low", "close"))
    gap = (o[0] - prev_close) / normal
    if abs(gap) < 0.1:
        return []
    side = 1 if gap > 0 else -1
    minutes = bars.index.hour * 60 + bars.index.minute
    end = 12 * 60 + 55 if minutes[-1] < 13 * 60 + 30 else 15 * 60 + 55
    out: list[dict] = []
    hi, low, armed, pos = h[0], lo[0], True, None
    for i in range(1, len(bars)):
        if minutes[i] >= end:
            break
        if (
            pos is None
            and armed
            and len(out) < 3
            and minutes[i] < 15 * 60
            and hi - low >= 0.25 * normal
        ):
            ext, rng = (hi if side > 0 else low), hi - low
            level, stop = ext - side * 0.25 * rng, ext - side * 0.5 * rng
            touched = lo[i] <= level if side > 0 else h[i] >= level
            if touched:
                fill = min(o[i], level) if side > 0 else max(o[i], level)
                if side * (fill - stop) > 0:
                    pos = {
                        "time": bars.index[i],
                        "side": side,
                        "entry": fill,
                        "stop": stop,
                        "risk": 0.25 * rng,
                    }
                armed = False
        if pos is not None:
            hit = lo[i] <= pos["stop"] if side > 0 else h[i] >= pos["stop"]
            last = i + 1 >= len(bars) or minutes[i + 1] >= end
            if hit or last:
                worse = min(o[i], pos["stop"]) if side > 0 else max(o[i], pos["stop"])
                if pos["time"] == bars.index[i]:
                    worse = pos["stop"]
                px = worse if hit else c[i]
                gain = side * (px - pos["entry"]) - 2 * COST
                out.append(
                    {
                        **pos,
                        "exit": px,
                        "exit_time": bars.index[i],
                        "r": gain / pos["risk"],
                        "gain": gain,
                    }
                )
                pos = None
        if (h[i] > hi) if side > 0 else (lo[i] < low):
            armed = True
        hi, low = max(hi, h[i]), min(low, lo[i])
    return out


def run(d: pd.DataFrame) -> pd.DataFrame:
    days = d.groupby(d.index.date)
    daily = days.agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    normal = (daily["high"] - daily["low"]).rolling(14).mean().shift()
    prev = daily["close"].shift()
    out: list[dict] = []
    for day, bars in days:
        if np.isfinite(normal[day]) and len(bars) > 20:
            out += trade_day(bars, prev[day], normal[day])
    t = pd.DataFrame(out)
    t["pct"] = np.minimum(0.01 / (t["risk"] / t["entry"]), 4.0) * t["gain"] / t["entry"]
    return t


def report(t: pd.DataFrame) -> str:
    def line(name: str, x: pd.DataFrame) -> str:
        r, eq = x["r"], (1 + x["pct"]).cumprod()
        fall = (1 - eq / np.maximum(eq.cummax(), 1)).max()
        s = r.mean() / r.std() * len(r) ** 0.5
        return f"{name:12}{len(x):5} trades {(r > 0).mean():5.0%} won  {r.mean():+.3f} R  t {s:+.2f}  account {eq.iloc[-1] - 1:+.1%}  fall {fall:.1%}"

    y = t["time"].dt.year
    rows = [line("all", t), line("to 2025", t[y < 2026])] + [
        line(str(k), g) for k, g in t.groupby(y)
    ]
    rows += [line("long", t[t.side > 0]), line("short", t[t.side < 0])]
    return "\n".join(rows)


if __name__ == "__main__":
    trades = run(load(sys.argv[2:]))
    trades.to_csv(sys.argv[1], index=False)
    print(report(trades))
