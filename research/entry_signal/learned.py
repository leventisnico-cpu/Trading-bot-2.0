"""A learned SPY entry before 11:00, and volume beside the move on stocks. Rules: NEXT_RULES.md.

python3 -m research.entry_signal.learned spy MINUTE_FILE FUND_FOLDER LAST_YEAR [TIME-MODEL ...]
python3 -m research.entry_signal.learned stocks HOUR_FOLDER DAILY_FOLDER

Needs scikit-learn, which the trading code does not use.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd

from research.entry_signal.run import account, tstat
from research.stock_day.run import load

FUNDS = [
    "TLT",
    "HYG",
    "GLD",
    "USO",
    "UUP",
    "EEM",
    "QQQ",
    "IWM",
    "XLF",
    "XLE",
    "XLK",
    "VIXY",
]
TIMES = {"9:35": 5, "10:00": 30, "10:30": 60}
OUT, COST, KEEP = 90, 1.2, 250


def tables(file: str) -> dict[str, pd.DataFrame]:
    """Day by minute (0 is 9:30) tables of SPY's session."""
    d = pd.read_csv(file)
    d.index = pd.DatetimeIndex(pd.to_datetime(d.pop("timestamp")))
    d = d[~d.index.duplicated()].sort_index().loc["2004-10":]
    d = d.between_time("09:30", "15:59")
    minute = d.index.hour * 60 + d.index.minute - 570
    out = {}
    for k in ("open", "high", "low", "close", "volume"):
        t = d[k].groupby([d.index.normalize(), minute]).first().unstack()
        out[k] = t.reindex(columns=range(390))
    full = out["close"].iloc[:, :120].notna().sum(axis=1) >= 110
    return {k: t[full] for k, t in out.items()}


def spy_inputs(
    t: dict[str, pd.DataFrame], funds: dict[str, pd.DataFrame], at: int
) -> tuple[pd.DataFrame, pd.Series]:
    """Inputs known at the opening of minute `at`, and the return from there to 11:00."""
    vol = t["volume"].fillna(0.0)
    c = t["close"].ffill(axis=1)
    first, last = t["open"].bfill(axis=1)[0], c[389]
    before = last.shift()
    unit = (last / before - 1).rolling(20).std().shift()
    now = c[at - 1]
    hi, lo = t["high"].max(axis=1), t["low"].min(axis=1)
    h, w = (
        t["high"].loc[:, : at - 1].max(axis=1),
        t["low"].loc[:, : at - 1].min(axis=1),
    )
    v = vol.loc[:, : at - 1]
    vwap = (c.loc[:, : at - 1] * v).sum(axis=1) / v.sum(axis=1)
    wild = c.loc[:, : at - 1].pct_change(axis=1).std(axis=1)
    x = {
        "gap": (first / before - 1) / unit,
        "since": (now / first - 1) / unit,
        "place": (now - w) / (h - w).where(h > w),
        "vwap": (now / vwap - 1) / unit,
        "high": (now / hi.shift() - 1) / unit,
        "low": (now / lo.shift() - 1) / unit,
        "close": (now / before - 1) / unit,
        "volume": np.log(v.sum(axis=1) / v.sum(axis=1).rolling(20).mean().shift()),
        "wild": np.log(wild / wild.rolling(20).mean().shift()),
        "day1": ((last / before - 1) / unit).shift(),
        "half1": ((last / c[359] - 1) / unit).shift(),
        "day5": (last / last.shift(5) - 1).shift() / unit,
        "day20": (last / last.shift(20) - 1).shift() / unit,
        "unit": np.log(unit),
    }
    for back in (5, 15, 30):
        if at > back:
            x[f"last{back}"] = (now / c[at - 1 - back] - 1) / unit
    f = pd.DataFrame(x)
    fo, fc = funds["open"], funds["close"]
    days = fc["SPY"].dropna().index
    night = fo.reindex(days)[FUNDS] / fc.reindex(days)[FUNDS].shift() - 1
    for n in FUNDS:
        f[n] = night[n].reindex(f.index) / unit
    vix = fc["^VIX"].dropna().reindex(days, method="ffill")
    f["vix"] = np.log(vix).shift().reindex(f.index)
    f["dvix"] = np.log(vix).diff().shift().reindex(f.index)
    f["weekday"] = f.index.dayofweek
    dates = Path(__file__).with_name("jobs_cpi_dates.txt").read_text().split()
    f["news"] = f.index.isin(pd.to_datetime(dates)).astype(float)
    start = t["open"].bfill(axis=1)[at]
    end = t["open"].bfill(axis=1)[OUT]
    good = unit.notna() & start.notna() & end.notna()
    return f[good].replace([np.inf, -np.inf], np.nan), (end / start - 1)[good]


Fit = Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]


def line(x: np.ndarray, y: np.ndarray, new: np.ndarray) -> np.ndarray:
    """Ridge on standardised inputs, clipped at 4, penalty equal to the number of rows."""
    m, s = np.nanmean(x, axis=0), np.nanstd(x, axis=0)
    s = np.where(s > 0, s, 1.0)

    def z(a: np.ndarray) -> np.ndarray:
        return np.nan_to_num(np.clip((a - m) / s, -4, 4))

    a = z(x)
    b = np.linalg.solve(a.T @ a + len(a) * np.eye(a.shape[1]), a.T @ (y - y.mean()))
    return z(new) @ b + y.mean()


def trees(x: np.ndarray, y: np.ndarray, new: np.ndarray) -> np.ndarray:
    from sklearn.ensemble import HistGradientBoostingRegressor

    m = HistGradientBoostingRegressor(
        learning_rate=0.03,
        max_iter=200,
        max_depth=3,
        min_samples_leaf=100,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=0,
    )
    return m.fit(x, y).predict(new)


MODELS: dict[str, Fit] = {"line": line, "trees": trees}


def by_year(x: pd.DataFrame, y: pd.Series, fit: Fit, last: int) -> pd.Series:
    """Forecast for each year from 2010, trained on all earlier years only."""
    unit = np.exp(x["unit"])
    target = (y / unit).clip(-3, 3)
    out = []
    for year in range(2010, last + 1):
        old, new = x.index.year < year, x.index.year == year
        if new.any():
            p = fit(x[old].to_numpy(), target[old].to_numpy(), x[new].to_numpy())
            out.append(pd.Series(p, x.index[new]))
    return pd.concat(out)


def strong(p: pd.Series) -> pd.Series:
    """Side to trade: only forecasts stronger than two thirds of the 250 before them."""
    bar = p.abs().rolling(KEEP).quantile(2 / 3).shift()
    return np.sign(p).where(p.abs() > bar, 0.0)


def show(name: str, side: pd.Series, y: pd.Series) -> None:
    gross = (side * y.reindex(side.index))[side != 0] * 1e4
    net = gross - COST
    half = " ".join(
        f"{n} {int((side == s).sum())} {gross[side[side != 0] == s].mean():+.2f}"
        for n, s in (("long", 1), ("short", -1))
    )
    print(
        f"{name:12} {len(net):5} trades {gross.mean():+6.2f} bp before, {net.mean():+6.2f} after, "
        f"t {tstat(net):+.2f} (before costs {tstat(gross):+.2f}), won {(net > 0).mean():.0%}; {half}"
    )


def spy(file: str, folder: str, last: int, only: list[str]) -> None:
    t, funds = tables(file), load(folder)
    t = {k: v.loc[: str(last)] for k, v in t.items()}
    begin = "2020" if last > 2019 else "2011"
    for name, at in TIMES.items():
        x, y = spy_inputs(t, funds, at)
        for model, fit in MODELS.items():
            if only and f"{name}-{model}" not in only:
                continue
            p = by_year(x, y, fit, last)
            show(f"{name}-{model}", strong(p).loc[begin:], y)


def hours(folder: str) -> dict[str, pd.DataFrame]:
    """What the hourly bars give: prices at the open, 10:30 (last and next) and 15:30, first-hour range and volume."""
    import json

    want = {
        "open": (570, "open"),
        "last": (570, "close"),
        "high": (570, "high"),
        "low": (570, "low"),
        "volume": (570, "volume"),
        "enter": (630, "open"),
        "leave": (870, "close"),
        "end": (930, "close"),
    }
    got: dict[str, dict[str, pd.Series]] = {k: {} for k in want}
    for f in sorted(Path(folder).glob("*.json")):
        try:
            r = json.loads(f.read_text())["chart"]["result"][0]
            q = r["indicators"]["quote"][0]
            idx = pd.DatetimeIndex(
                pd.to_datetime(r["timestamp"], unit="s", utc=True)
            ).tz_convert("America/New_York")
        except (KeyError, TypeError, ValueError):
            continue
        minute, days = idx.hour * 60 + idx.minute, idx.normalize().tz_localize(None)
        for k, (m, col) in want.items():
            pick = np.asarray(minute == m)
            s = pd.Series(np.asarray(q[col], dtype=float)[pick], days[pick])
            got[k][f.stem] = s[~s.index.duplicated()]
    return {k: pd.DataFrame(v).sort_index() for k, v in got.items()}


def stock_inputs(
    h: dict[str, pd.DataFrame], close: pd.DataFrame
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, pd.Series]:
    """Inputs per stock at 10:30, the move to 15:30, and SPY's move."""
    day = h["enter"].index
    c = close.reindex(day)
    before = c.shift()

    def less_spy(r: pd.DataFrame) -> pd.DataFrame:
        r = r.where(r.abs() < 0.4)
        return r.sub(r["SPY"], axis=0).drop(columns="SPY")

    move = less_spy(h["last"] / before - 1)
    usual = move.rolling(63, min_periods=50).std().shift()
    much = h["volume"].where(h["volume"] > 0)
    much = (much / much.rolling(20, min_periods=15).mean().shift()).drop(columns="SPY")
    later = h["leave"] / h["enter"] - 1
    rest = less_spy(later)
    x = {
        "move": move / usual,
        "volume": much.div(much.median(axis=1), axis=0),
        "gap": less_spy(h["open"] / before - 1) / usual,
        "hour": less_spy(h["last"] / h["open"] - 1) / usual,
        "place": ((h["last"] - h["low"]) / (h["high"] - h["low"])).drop(columns="SPY"),
        "day1": less_spy(c / before - 1).shift() / usual,
        "day5": less_spy(c / c.shift(5) - 1).shift() / usual,
        "day20": less_spy(c / c.shift(20) - 1).shift() / usual,
        "usual": usual,
        "same": rest.rolling(20, min_periods=15).mean().shift() / usual,
    }
    x = {k: v.replace([np.inf, -np.inf], np.nan) for k, v in x.items()}
    # A few stocks have hourly prices but no daily ones; every table keeps the same columns.
    both = usual.columns.intersection(rest.columns).intersection(close.columns)
    x = {k: v[both] for k, v in x.items()}
    return x, later[both].where(rest[both].notna()), later["SPY"]


def ranked(
    x: dict[str, pd.DataFrame], y: pd.DataFrame, spy_move: pd.Series
) -> pd.DataFrame:
    """N3: the ten best and ten worst forecasts of each day, learned from earlier days only."""
    target = (y.sub(spy_move, axis=0) / x["usual"]).clip(-3, 3)
    n, names = len(y), list(x)
    a = np.stack([x[k].reindex_like(y).to_numpy() for k in names], axis=2)
    b = target.to_numpy()
    side = np.zeros(b.shape)
    known = ~np.isnan(a[:, :, 0])
    for s in range(250, n, 63):
        e = min(s + 63, n)
        ok = known[:s] & ~np.isnan(b[:s])
        cells = np.argwhere(known[s:e])
        p = trees(a[:s][ok], b[:s][ok], a[s:e][known[s:e]])
        for d in range(e - s):
            mine = np.flatnonzero(cells[:, 0] == d)
            if len(mine) >= 100:
                order = mine[np.argsort(p[mine], kind="stable")]
                side[s + d, cells[order[:10], 1]] = -1
                side[s + d, cells[order[-10:], 1]] = 1
    return pd.DataFrame(side, y.index, y.columns)


def stocks(hour: str, daily: str) -> None:
    h = hours(hour)
    x, y, m = stock_inputs(h, load(daily)["close"])
    big, much = x["move"].abs() >= 2, x["volume"]
    go = np.sign(x["move"])
    cut = {"2024-02 to 2025-06": ("2024", "2025-06"), "2025-07 on": ("2025-07", "2027")}
    sides = {
        "N1": go.where(big & (much >= 2), 0.0),
        "N2": -go.where(big & (much <= 1.25), 0.0),
        "N3": ranked(x, y, m),
    }
    for name, s in sides.items():
        s = s.where(y.notna(), 0.0).fillna(0.0)
        begin = s.index[63 if name != "N3" else 250]
        passed = True
        for label, (a, b) in (
            cut if name != "N3" else {"all": ("2024", "2027")}
        ).items():
            if not passed:
                break
            q, d, e = (v.loc[begin:].loc[a:b] for v in (s, y, m))
            ex = (q * d.sub(e, axis=0)).where(q != 0)
            r5, r10 = (account(q, d.fillna(0.0), e, k) for k in (5.0, 10.0))
            print(
                f"{name} {label}: {int(ex.count().sum())} trades on {len(q)} days, "
                f"{np.nanmean(ex.to_numpy()) * 1e4:+.1f} bp before costs (t {tstat(ex.mean(axis=1).dropna()):+.2f}); "
                f"5 bp: t {tstat(r5):+.2f}, {r5.sum():+.1%}; 10 bp: t {tstat(r10):+.2f}"
            )
            passed = tstat(r5) >= 2


if __name__ == "__main__":
    if sys.argv[1] == "spy":
        spy(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5:])
    else:
        stocks(sys.argv[2], sys.argv[3])
