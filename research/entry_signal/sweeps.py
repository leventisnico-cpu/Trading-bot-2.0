"""Do liquidity sweeps explain the breakaway's losses, and do three fixes help? Rules: SWEEP_RULES.md.

python3 -m research.entry_signal.sweeps MINUTE_FILE [TEAM_TRADES_CSV]
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from research.entry_signal.run import tstat

LOOKS, OUT, DAYS = (30, 60), 90, 14  # minutes after 9:30
CENT, QUIET, GAP = 0.01, 0.006, 0.5


def grid(
    file: str, since: str = "2004-10"
) -> tuple[dict[str, np.ndarray], pd.DatetimeIndex, np.ndarray]:
    """Day by minute tables from 9:30, filled forward, and the high and low before the open."""
    d = pd.read_csv(file)
    d.index = pd.DatetimeIndex(pd.to_datetime(d.pop("timestamp")))
    d = d[~d.index.duplicated()].sort_index().loc[since:]
    day, minute = d.index.normalize(), d.index.hour * 60 + d.index.minute - 570
    inside = (minute >= 0) & (minute < 390)
    t = {
        k: d[k][inside]
        .groupby([day[inside], minute[inside]])
        .first()
        .unstack()
        .reindex(columns=range(390))
        for k in ("open", "high", "low", "close", "volume")
    }
    full = t["close"].iloc[:, :100].notna().sum(axis=1) >= 90
    t = {k: v[full] for k, v in t.items()}
    close = t["close"].ffill(axis=1)
    for k in ("open", "high", "low"):
        t[k] = t[k].fillna(close.shift(axis=1)).bfill(axis=1)
    t["close"], t["volume"] = close.bfill(axis=1), t["volume"].fillna(0.0)
    early = (minute >= -330) & (minute < 0)
    g = d[early].groupby(day[early])
    pre = np.c_[
        g["high"].max().reindex(close.index), g["low"].min().reindex(close.index)
    ]
    return {k: v.to_numpy() for k, v in t.items()}, close.index, pre


def lines(a: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Upper and lower line at the end of every 5-minute bar up to 11:00, and what is known at the open."""
    c, o = a["close"], a["open"][:, 0]
    last = pd.Series(c[:, -1])
    before = last.shift().to_numpy()
    five = c[:, 4:OUT:5]
    usual = (
        pd.DataFrame(np.abs(five / o[:, None] - 1)).shift().rolling(DAYS).mean()
    ).to_numpy()
    n = OUT // 5
    hi, lo, v = (
        f(a[k][:, :OUT].reshape(-1, n, 5), axis=2)
        for f, k in ((np.max, "high"), (np.min, "low"), (np.sum, "volume"))
    )
    vwap = np.cumsum((hi + lo + five) / 3 * v, axis=1) / np.cumsum(v, axis=1)
    return {
        "five": five,
        "up": np.maximum(np.maximum(o, before)[:, None] * (1 + usual), vwap),
        "down": np.minimum(np.minimum(o, before)[:, None] * (1 - usual), vwap),
        "before": before,
        "unit": last.pct_change().rolling(DAYS).std().shift().to_numpy(),
    }


def swept(
    a: dict[str, np.ndarray], pre: np.ndarray, d: int, look: int, side: int
) -> bool:
    """Price has been beyond yesterday's or the pre-open extreme today and is back behind it at the look."""
    k, pick = ("high", max) if side > 0 else ("low", min)
    col = 0 if side > 0 else 1
    now, far = a["close"][d, look - 1], pick(a[k][d, :look])
    levels = (pick(a[k][d - 1]), pre[d, col])
    return any(side * (far - x) > 0 > side * (now - x) for x in levels)


def trades(a: dict[str, np.ndarray], pre: np.ndarray, kind: str) -> pd.DataFrame:
    """kind: now, F1, F2 or F3. One row per trade: day, side, minute in, minute out, line."""
    x = lines(a)
    five, up, down = x["five"], x["up"], x["down"]
    o, before, unit = a["open"][:, 0], x["before"], x["unit"]
    gap = o / before - 1
    rows = []
    for d in range(1, len(o)):
        if not unit[d] >= QUIET or np.isnan(up[d, 5]):
            continue
        go = np.sign(gap[d])
        if abs(gap[d]) >= GAP * unit[d] and go * (five[d, 5] - o[d]) > 0:
            continue
        side = {
            m: int(five[d, m // 5 - 1] > up[d, m // 5 - 1])
            - int(five[d, m // 5 - 1] < down[d, m // 5 - 1])
            for m in LOOKS
        }

        def beyond(s: int, bar: int, d: int = d) -> bool:
            return five[d, bar] > up[d, bar] if s > 0 else five[d, bar] < down[d, bar]

        held = 0
        for m in LOOKS:
            s = side[m]
            if held and s == held:
                continue
            held = 0
            if not s:
                continue
            bar, enter = m // 5 - 1, m
            if kind == "F1" and swept(a, pre, d, m, s):
                continue
            if kind == "F2":
                if not beyond(s, bar + 1):
                    continue
                enter = m + 5
            leave = 60 if m == 30 and side[60] != s else OUT
            if kind == "F3":
                back = [b for b in range(bar + 1, bar + 4) if not beyond(s, b)]
                if back:
                    rows.append((d, -s, (back[0] + 1) * 5, OUT, np.nan))
                break
            rows.append((d, s, enter, leave, (up if s > 0 else down)[d, bar]))
            held = s
    t = pd.DataFrame(rows, columns=["d", "side", "enter", "leave", "line"])
    i, e, q = (t[k].to_numpy(dtype=int) for k in ("d", "enter", "leave"))
    t["entry"], t["exit"] = a["open"][i, e], a["open"][i, q]
    t["gross"] = t.side * (t.exit / t.entry - 1) * 1e4
    t["net"] = t.gross - 2 * CENT / t.entry * 1e4
    return t


def snaps(
    a: dict[str, np.ndarray], t: pd.DataFrame, flips: int = 200
) -> tuple[np.ndarray, float]:
    """Which trades closed back behind the line within 15 minutes, and how many would with random signs."""
    i, e = t["d"].to_numpy(), t["enter"].to_numpy()
    path = np.c_[
        t["entry"], np.stack([a["close"][i, e + k] for k in range(15)], axis=1)
    ]
    s, line = t["side"].to_numpy(), t["line"].to_numpy()
    steps = np.diff(np.log(path), axis=1)
    real = np.zeros(len(t), dtype=bool)
    for k in (5, 10, 15):
        real |= s * (path[:, k] - line) < 0
    rng, share = np.random.default_rng(0), []
    for _ in range(flips):
        p = path[:, :1] * np.exp(np.cumsum(steps * rng.choice([-1, 1], steps.shape), 1))
        share.append(
            np.any([s * (p[:, k - 1] - line) < 0 for k in (5, 10, 15)], axis=0).mean()
        )
    return real, float(np.mean(share))


def per_day(t: pd.DataFrame, days: int, col: str = "net") -> np.ndarray:
    return t.groupby("d")[col].sum().reindex(range(days), fill_value=0.0).to_numpy()


def show(name: str, t: pd.DataFrame) -> None:
    n = t.groupby("d")["net"].sum()
    print(
        f"  {name:4} {len(t):5} trades, won {(t.net > 0).mean():.0%}, {t.gross.mean():+.2f} bp before, {t.net.mean():+.2f} after, t {tstat(n):+.2f}"
    )


def main(file: str, team: str | None) -> None:
    a, days, pre = grid(file)
    got = {k: trades(a, pre, k) for k in ("now", "F1", "F2", "F3")}
    if team:
        b = pd.read_csv(team)
        b = b[b.why_in.str.startswith("Half-hourly")]
        at = pd.to_datetime(b.opened_utc).dt.tz_convert("America/New_York")
        ours = got["now"]
        mine = {(days[r.d].date(), 570 + r.enter): r.side for r in ours.itertuples()}
        b = b[(at.dt.tz_localize(None) <= days[-1]).to_numpy()]
        at = at[b.index]
        want = {
            (w.date(), w.hour * 60 + w.minute): 1 if s == "long" else -1
            for w, s in zip(at, b.side, strict=True)
        }
        since = {k for k in mine if k[0].year >= 2020}
        same = sum(mine.get(k) == s for k, s in want.items())
        print(
            f"Team list to {days[-1].date()}: {len(want)} trades, {same} also here; here since 2020: {len(since)}"
        )
    for first, last in (("2005", "2019"), ("2020", "2026"), ("2024", "2026")):
        ok = np.flatnonzero((days >= first) & (days < str(int(last) + 1)))
        cut = {k: t[t.d.isin(ok)].reset_index(drop=True) for k, t in got.items()}
        print(f"{first} to {min(days[ok[-1]], days[-1]).date()}")
        base = cut["now"]
        real, luck = snaps(a, base)
        err = (luck * (1 - luck) / len(base)) ** 0.5
        print(
            f"  snapped back within 15 minutes: {real.mean():.1%}, by chance {luck:.1%} (gap {(real.mean() - luck) / err:+.1f} standard errors); "
            f"those made {base.net[real].mean():+.1f} bp, the others {base.net[~real].mean():+.1f}; "
            f"{real[base.net <= 0].mean():.0%} of losers and {real[base.net > 0].mean():.0%} of winners snapped back; move before costs {base.gross.mean():+.2f} bp, t {tstat(base.groupby('d').gross.sum()):+.2f}"
        )
        for k, t in cut.items():
            show(k, t)
            if k in ("F1", "F2"):
                diff = per_day(t, len(days))[ok] - per_day(base, len(days))[ok]
                diff = diff[np.isin(ok, base.d)]
                print(
                    f"       against now: {diff.mean():+.2f} bp a trading day, t {tstat(pd.Series(diff)):+.2f}"
                )
        skipped = base.merge(cut["F1"][["d", "enter"]], how="left", indicator=True)
        out = skipped[skipped._merge == "left_only"]
        print(f"       F1 skipped {len(out)} trades that made {out.net.mean():+.2f} bp")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
