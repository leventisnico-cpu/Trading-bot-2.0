"""Backtest of the rules in RULES.md. Usage: backtest.py DATA_DIR {is,oos,holdout}"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

FX = {
    "EUR": "Euro",
    "GBP": "United Kingdom",
    "JPY": "Japan",
    "AUD": "Australia",
    "CAD": "Canada",
    "CHF": "Switzerland",
    "NZD": "New Zealand",
}
ETF = ["SPY", "QQQ", "DIA", "IWM"]
FOREIGN = ["GER40", "JP225", "UK100", "HK50"]
TREND = [*FX, "SPY", "QQQ", "GLD", "BRENT", *FOREIGN]
SIDE_BP = {**dict.fromkeys(FX, 1.5), **dict.fromkeys([*ETF, *FOREIGN], 2.0), "GLD": 2.5, "BRENT": 5.0}
DIVIDEND = {"SPY": 0.018, "DIA": 0.018, "IWM": 0.018, "QQQ": 0.007}
# Yearly average US policy rate, percent, typed from memory and rounded.
CASH = {
    2000: 6.2, 2001: 3.9, 2002: 1.7, 2003: 1.1, 2004: 1.35, 2005: 3.2, 2006: 5.0,
    2007: 5.0, 2008: 1.9, 2009: 0.16, 2010: 0.18, 2011: 0.10, 2012: 0.14, 2013: 0.11,
    2014: 0.09, 2015: 0.13, 2016: 0.40, 2017: 1.0, 2018: 1.8, 2019: 2.2, 2020: 0.4,
    2021: 0.1, 2022: 1.7, 2023: 5.0, 2024: 5.1, 2025: 4.2, 2026: 3.6,
}  # fmt: skip
MARKUP = 0.025
TARGET_VOL = 0.06
MAX_GROSS = 4.0
DIP_RISK = 0.00125
YEAR = 252
PERIODS = {
    "is": ("2001-01-01", "2012-12-31"),
    "oos": ("2013-01-01", "2023-12-31"),
    "holdout": ("2024-01-01", "2026-12-31"),
}


def load(data: Path, end: str) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Closing prices on US trading days, and daily bars for the four US funds."""
    bars = {}
    for s in ETF:
        bars[s] = pd.read_csv(data / f"{s.lower()}_1d_max.csv", parse_dates=["date"], index_col="date").loc[:end]
    days = bars["SPY"].loc["1999-01-01":].index
    fx = pd.read_csv(data / "fx.csv", parse_dates=["Date"])
    cols = {}
    for s, country in FX.items():
        one = fx[fx["Country"] == country].set_index("Date")["Exchange rate"]
        cols[s] = 1.0 / one  # the file quotes every currency per US dollar
    cols["SPY"], cols["QQQ"] = bars["SPY"]["close"], bars["QQQ"]["close"]
    cols["GLD"] = pd.read_csv(data / "gld_1d_max.csv", parse_dates=["date"], index_col="date")["close"]
    cols["BRENT"] = pd.read_csv(data / "brent.csv", parse_dates=["Date"], index_col="Date")["Price"]
    for s in FOREIGN:
        cols[s] = pd.read_csv(data / f"{s}.cash_D1.csv", parse_dates=["date"], index_col="date")["close"]
    closes = {s: c.dropna().sort_index().reindex(days, method="ffill", limit=5) for s, c in cols.items()}
    return pd.DataFrame(closes)[TREND], bars


def trend_weights(px: pd.DataFrame) -> pd.DataFrame:
    """Position held over each day's return, as a multiple of equity."""
    ret = px.pct_change(fill_method=None)
    signal = sum(np.sign(px / px.shift(n) - 1) for n in (21, 63, 252)) / 3
    vol = ret.rolling(60).std() * np.sqrt(YEAR)
    last = px.index.to_series().groupby([px.index.year, px.index.month]).max()
    rows = {}
    for day in last[:-1]:
        i = px.index.get_loc(day)
        window = ret.iloc[max(0, i - YEAR + 1) : i + 1]
        ok = [s for s in px if len(window) == YEAR and window[s].notna().all() and np.isfinite(signal[s].iloc[i])]
        if not ok:
            continue
        raw = (signal[ok].iloc[i] / vol[ok].iloc[i]).to_numpy()
        risk = np.sqrt(raw @ (window[ok].cov().to_numpy() * YEAR) @ raw)
        if risk == 0:
            continue
        w = raw * TARGET_VOL / risk
        w *= min(1.0, MAX_GROSS / np.abs(w).sum())
        rows[day] = pd.Series(w, index=ok)
    w = pd.DataFrame(rows).T.reindex(columns=px.columns).fillna(0.0)
    # Decided at close t, traded at close t+1, first return earned on t+2.
    return w.reindex(px.index).ffill().shift(2).fillna(0.0)


def carry(symbol: str, w: pd.Series, mult: float) -> pd.Series:
    """Yearly financing cost of holding w, positive is a cost."""
    cost = w.abs() * MARKUP * mult
    if symbol in FX or symbol in FOREIGN:
        return cost
    cash = pd.Series(w.index.year, index=w.index).map(CASH) / 100
    return cost + w * (cash - DIVIDEND.get(symbol, 0.0))


def trend_returns(px: pd.DataFrame, mult: float = 1.0) -> pd.DataFrame:
    w = trend_weights(px)
    ret = px.pct_change(fill_method=None).fillna(0.0)
    held = w.shift(1).fillna(0.0) * (1 + ret.shift(1).fillna(0.0))
    out = {}
    for s in px:
        trade = (w[s] - held[s]).abs()
        # Positions drift within the month; only month-start changes are trades.
        trade = trade.where(w[s] != w[s].shift(1), 0.0)
        out[s] = w[s] * ret[s] - trade * SIDE_BP[s] / 1e4 * mult - carry(s, w[s], mult) / YEAR
    return pd.DataFrame(out)


def dip_returns(bars: dict[str, pd.DataFrame], days: pd.Index, mult: float = 1.0, next_open: bool = False) -> pd.DataFrame:
    out = {}
    for s, b in bars.items():
        ret = b["close"].pct_change()
        spread = (b["high"] - b["low"]).replace(0.0, np.nan)
        strength = (b["close"] - b["low"]) / spread
        size = DIP_RISK / ret.rolling(60).std()
        w = size.where(strength < 0.10, 0.0).shift(1).fillna(0.0)  # held over day t+1
        side = SIDE_BP[s] / 1e4 * mult
        if next_open:
            gross = b["close"] / b["open"] - 1
            trades = 2 * w
        else:
            gross = ret
            trades = (w - w.shift(1).fillna(0.0)).abs()
            # The sale of yesterday's position is booked on the day it is sold.
        financing = 0.0 if next_open else carry(s, w, mult) / YEAR
        out[s] = (w * gross - trades * side - financing).reindex(days).fillna(0.0)
    return pd.DataFrame(out)


def stats(r: pd.Series) -> dict[str, float]:
    eq = (1 + r).cumprod()
    peak = eq.cummax().clip(lower=1.0)
    return {
        "return %/yr": 100 * (eq.iloc[-1] ** (YEAR / len(r)) - 1),
        "vol %": 100 * r.std() * np.sqrt(YEAR),
        "Sharpe": r.mean() / r.std() * np.sqrt(YEAR),
        "worst fall %": 100 * (1 - eq / peak).max(),
        "worst day %": 100 * r.min(),
    }


def funded(r: pd.Series, horizon_months: int = 36) -> dict[str, float]:
    """Share of monthly starts that pass both steps, and 12-month survival after."""
    x = r.to_numpy()
    starts = np.flatnonzero(pd.Series(r.index.to_period("M")).ne(pd.Series(r.index.to_period("M")).shift()).to_numpy())
    limit = horizon_months * 21
    result, days_taken, survived, gain = [], [], [], []
    for s in starts:
        if s + limit > len(x):
            break
        i, outcome = s, "pass"
        for target in (0.10, 0.05):
            bal = 1.0
            step = "open"
            while i < s + limit:
                pnl = bal * x[i]
                bal += pnl
                i += 1
                if pnl <= -0.05 or bal <= 0.90:
                    step = "breach"
                    break
                if bal >= 1 + target:
                    step = "pass"
                    break
            if step != "pass":
                outcome = step
                break
        result.append(outcome)
        if outcome == "pass":
            days_taken.append(i - s)
            if i + YEAR <= len(x):
                bal, ok = 1.0, True
                for v in x[i : i + YEAR]:
                    ok = ok and bal * v > -0.05
                    bal *= 1 + v
                    ok = ok and bal > 0.90
                survived.append(ok)
                gain.append(bal - 1)
    n = len(result)
    return {
        "starts": n,
        "pass %": 100 * result.count("pass") / n,
        "breach %": 100 * result.count("breach") / n,
        "unfinished %": 100 * result.count("open") / n,
        "median months to pass": float(np.median(days_taken)) / 21 if days_taken else np.nan,
        "survive 12m %": 100 * float(np.mean(survived)) if survived else np.nan,
        "median 12m return %": 100 * float(np.median(gain)) if gain else np.nan,
    }


def sharpe_interval(r: pd.Series, block: int = 21, n: int = 2000) -> tuple[float, float]:
    rng = np.random.default_rng(7)
    x = r.to_numpy()
    k = int(np.ceil(len(x) / block))
    first = rng.integers(0, len(x) - block + 1, (n, k))
    draws = x[(first[..., None] + np.arange(block)).reshape(n, -1)]
    s = draws.mean(1) / draws.std(1) * np.sqrt(YEAR)
    return float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))


def main() -> None:
    data, period = Path(sys.argv[1]), sys.argv[2]
    start, end = PERIODS[period]
    px, bars = load(data, end)
    dip = dip_returns(bars, px.index)
    tr = trend_returns(px)
    runs = {
        "P": tr.sum(axis=1) + dip.sum(axis=1),
        "D1 trend": tr.sum(axis=1),
        "D2 dip": dip.sum(axis=1),
        "D3 next open": tr.sum(axis=1) + dip_returns(bars, px.index, next_open=True).sum(axis=1),
        "D4 double cost": trend_returns(px, 2).sum(axis=1) + dip_returns(bars, px.index, 2).sum(axis=1),
    }
    runs = {k: v.loc[start:end] for k, v in runs.items()}
    pd.set_option("display.width", 200)
    print(f"{period}: {runs['P'].index[0].date()} to {runs['P'].index[-1].date()}")
    print(pd.DataFrame({k: stats(v) for k, v in runs.items()}).T.round(2).to_string())
    p = runs["P"]
    print("Sharpe 95% interval, P:", [round(v, 2) for v in sharpe_interval(p)])
    print("correlation trend/dip:", round(runs["D1 trend"].corr(runs["D2 dip"]), 2))
    print("yearly %, P:", (100 * ((1 + p).groupby(p.index.year).prod() - 1)).round(1).to_dict())
    print("trend by market, %/yr:", (100 * YEAR * tr.loc[start:end].mean()).round(2).to_dict())
    print("funded simulation:")
    print(pd.DataFrame({k: funded(v) for k, v in runs.items()}).T.round(1).to_string())


if __name__ == "__main__":
    main()
