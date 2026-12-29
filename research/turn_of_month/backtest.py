"""Backtest of the rules in RULES.md. Usage: backtest.py DATA_DIR {is,oos,holdout}"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1] / "quant"))
import backtest as base  # noqa: E402

MARKETS = ["SPY", "QQQ"]
DAILY_RISK = 0.0035
MAX_WEIGHT = 1.5


def turn_days(days: pd.DatetimeIndex) -> pd.Series:
    """True on the last trading day of a month and the first three of the next."""
    month = pd.Series(days.to_period("M"), index=days)
    from_start = month.groupby(month).cumcount()
    from_end = month.groupby(month).cumcount(ascending=False)
    # The data can stop mid-month, so its final day is not taken as a month end.
    from_end[month == month.iloc[-1]] = 99
    return (from_start < 3) | (from_end == 0)


def weights(close: pd.Series, hold: pd.Series) -> pd.Series:
    """Share of equity held over each day's return, sized at the close before entry."""
    size = (DAILY_RISK / close.pct_change(fill_method=None).rolling(60).std()).clip(upper=MAX_WEIGHT).shift(1)
    entry = hold & ~hold.shift(1, fill_value=False)
    return size.where(entry).ffill().where(hold, 0.0).fillna(0.0)


def returns(px: pd.DataFrame, inverse: bool = False, mult: float = 1.0) -> tuple[pd.Series, pd.Series]:
    hold = turn_days(px.index)
    if inverse:
        hold = ~hold
    total = pd.Series(0.0, index=px.index)
    exposure = pd.Series(0.0, index=px.index)
    for m in MARKETS:
        w = weights(px[m], hold)
        # A trade is booked on the first day held and on the first day out.
        trade = (w - w.shift(1).fillna(0.0)).abs()
        ret = px[m].pct_change(fill_method=None).fillna(0.0)
        total += w * ret - trade * base.SIDE_BP[m] / 1e4 * mult - base.carry(m, w, mult) / base.YEAR
        exposure += w
    return total, exposure


def main() -> None:
    start, end = base.PERIODS[sys.argv[2]]
    px, _ = base.load(Path(sys.argv[1]), end)
    runs = {"P": returns(px), "D1 other days": returns(px, inverse=True), "D2 double cost": returns(px, mult=2)}
    rows = {}
    for name, (r, w) in runs.items():
        r, w = r.loc[start:end], w.loc[start:end]
        rows[name] = base.stats(r) | {
            "days held %": 100 * (w > 0).mean(),
            "bp per day per 1x": 1e4 * r.sum() / w.sum(),
        }
    print(pd.DataFrame(rows).T.round(2).to_string())
    p = runs["P"][0].loc[start:end]
    print("Sharpe 95% interval, P:", [round(v, 2) for v in base.sharpe_interval(p)])
    print("yearly %, P:", (100 * ((1 + p).groupby(p.index.year).prod() - 1)).round(1).to_dict())
    print("halves %:", [round(100 * float(np.prod(1 + h) - 1), 1) for h in np.array_split(p, 2)])


if __name__ == "__main__":
    main()
