"""Backtest of the rules in RULES.md. Usage: backtest.py DATA_DIR {is,oos}

DATA_DIR is the `data/futures` folder of pysystemtrade.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

GROUPS = {
    "shares": ["SP500_micro", "NASDAQ_micro", "DAX", "FTSE100"],
    "bonds": ["US5", "US10", "US20", "BUND", "GILT"],
    "currencies": ["EUR", "GBP", "JPY", "AUD", "CAD", "CHF", "MXP"],
    "metals and energy": ["GOLD_micro", "SILVER", "COPPER", "CRUDE_W_mini", "GAS_US", "HEATOIL"],
    "farm goods": ["CORN", "SOYBEAN", "WHEAT", "LIVECOW", "SUGAR11"],
}
MARKETS = [m for g in GROUPS.values() for m in g]
CAPITAL = 1_000_000
TARGET_VOL = 0.10
YEAR = 252
PERIODS = {"is": ("2001-01-01", "2012-12-31"), "oos": ("2013-01-01", "2024-03-28")}


def daily(path: Path, columns: list[str], end: str) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["DATETIME"], index_col="DATETIME")[columns].loc[:end]
    df = df.groupby(df.index.normalize()).last()
    return df[df.index.dayofweek < 5]


def load(data: Path, end: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Daily dollar change per contract, roll days, and cost per contract and side."""
    info = pd.read_csv(data / "csvconfig" / "instrumentconfig.csv", index_col="Instrument")
    spread = pd.read_csv(data / "csvconfig" / "spreadcosts.csv", index_col="Instrument")["SpreadCost"]
    adjusted, contract = {}, {}
    for m in MARKETS:
        adjusted[m] = daily(data / "adjusted_prices_csv" / f"{m}.csv", ["price"], end)["price"].dropna()
        contract[m] = daily(data / "multiple_prices_csv" / f"{m}.csv", ["PRICE_CONTRACT"], end)["PRICE_CONTRACT"]
    days = adjusted["US10"].loc["1998-01-01":].index
    fx = {"USD": pd.Series(1.0, index=days)}
    for c in ("EUR", "GBP"):
        fx[c] = daily(data / "multiple_prices_csv" / f"{c}.csv", ["PRICE"], end)["PRICE"].reindex(days, method="ffill")
    change, roll, cost = {}, {}, {}
    for m in MARKETS:
        rate = fx[info.loc[m, "Currency"]] * info.loc[m, "Pointsize"]
        price = adjusted[m].reindex(days, method="ffill", limit=5)
        change[m] = price.diff() * rate
        held = contract[m].dropna().reindex(days, method="ffill")
        roll[m] = held.ne(held.shift()) & held.shift().notna()
        cost[m] = spread[m] * rate + info.loc[m, "PerBlock"] * fx[info.loc[m, "Currency"]]
    return pd.DataFrame(change), pd.DataFrame(roll), pd.DataFrame(cost)


def contracts(change: pd.DataFrame, whole: bool = True) -> pd.DataFrame:
    """Contracts held over each day's change."""
    signal = sum(np.sign(change.rolling(n).sum()) for n in (21, 63, 252)) / 3
    vol = change.rolling(60).std() * np.sqrt(YEAR)
    last = change.index.to_series().groupby([change.index.year, change.index.month]).max()
    rows = {}
    for day in last[:-1]:
        i = change.index.get_loc(day)
        window = change.iloc[max(0, i - YEAR + 1) : i + 1]
        ok = [m for m in change if len(window) == YEAR and window[m].notna().all() and vol[m].iloc[i] > 0]
        if not ok:
            continue
        raw = (signal[ok].iloc[i] / vol[ok].iloc[i]).to_numpy()
        risk = np.sqrt(raw @ (window[ok].cov().to_numpy() * YEAR) @ raw)
        if risk == 0:
            continue
        n = raw * TARGET_VOL * CAPITAL / risk
        rows[day] = pd.Series(np.round(n) if whole else n, index=ok)
    n = pd.DataFrame(rows).T.reindex(columns=change.columns).fillna(0.0)
    # Decided at close t, traded at close t+1, first change earned on t+2.
    return n.reindex(change.index).ffill().shift(2).fillna(0.0)


def profit(change, roll, cost, whole=True, mult=1.0) -> pd.DataFrame:
    """Daily dollars per market after costs."""
    n = contracts(change, whole)
    traded = (n - n.shift().fillna(0.0)).abs() + 2 * n.abs() * roll
    return n * change.fillna(0.0) - traded * cost.ffill().fillna(0.0) * mult


def stats(p: pd.Series) -> dict[str, float]:
    r = p / CAPITAL
    eq = r.cumsum()
    return {
        "return %/yr": 100 * r.mean() * YEAR,
        "vol %": 100 * r.std() * np.sqrt(YEAR),
        "Sharpe": r.mean() / r.std() * np.sqrt(YEAR),
        "worst fall %": 100 * (eq.cummax().clip(lower=0.0) - eq).max(),
        "worst day %": 100 * r.min(),
        "worst month %": 100 * r.groupby(r.index.to_period("M")).sum().min(),
    }


def sharpe_interval(p: pd.Series, block: int = 21, n: int = 2000) -> tuple[float, float]:
    rng = np.random.default_rng(7)
    x = p.to_numpy()
    first = rng.integers(0, len(x) - block + 1, (n, int(np.ceil(len(x) / block))))
    draws = x[(first[..., None] + np.arange(block)).reshape(n, -1)]
    s = draws.mean(1) / draws.std(1) * np.sqrt(YEAR)
    return float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))


def main() -> None:
    start, end = PERIODS[sys.argv[2]]
    change, roll, cost = load(Path(sys.argv[1]), end)
    by_market = profit(change, roll, cost).loc[start:end]
    runs = {
        "P": by_market.sum(axis=1),
        "D1 fractions": profit(change, roll, cost, whole=False).loc[start:end].sum(axis=1),
        "D2 double cost": profit(change, roll, cost, mult=2).loc[start:end].sum(axis=1),
    }
    p = runs["P"]
    print(f"{sys.argv[2]}: {p.index[0].date()} to {p.index[-1].date()}")
    print(pd.DataFrame({k: stats(v) for k, v in runs.items()}).T.round(2).to_string())
    print("Sharpe 95% interval, P:", [round(v, 2) for v in sharpe_interval(p)])
    print("yearly %, P:", (100 * p.groupby(p.index.year).sum() / CAPITAL).round(1).to_dict())
    scale = 100 * YEAR / CAPITAL
    print("by group, %/yr:", {g: round(float(by_market[m].sum(axis=1).mean() * scale), 2) for g, m in GROUPS.items()})
    print("by market, %/yr:", (by_market.mean() * scale).round(2).to_dict())


if __name__ == "__main__":
    main()
