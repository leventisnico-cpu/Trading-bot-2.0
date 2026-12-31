"""Buy at the open of the last day before a stock joins the S&P 500, sell at the close. Rules: RULES.md.

python3 -m research.entry_signal.index_run PRICE_FOLDER
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from research.entry_signal.run import tstat
from research.stock_day.run import load


def trades(
    px: dict[str, pd.DataFrame], adds: pd.DataFrame, cost: float = 10.0
) -> pd.DataFrame:
    day = px["close"] / px["open"] - 1
    sessions = px["close"]["SPY"].dropna().index
    rows = []
    for when, stock in zip(pd.to_datetime(adds["date"]), adds["added"], strict=True):
        name = str(stock).strip().replace(".", "-")
        before = sessions[sessions < when]
        if name not in day or not len(before) or pd.isna(day.at[before[-1], name]):
            continue
        d = before[-1]
        rows.append(
            {
                "day": d,
                "stock": name,
                "net_bp": (day.at[d, name] - day.at[d, "SPY"]) * 1e4 - cost,
            }
        )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    adds = pd.read_csv(Path(__file__).parent / "index_additions.csv")
    t = trades(load(sys.argv[1]), adds)
    print(f"{len(t)} of {len(adds)} additions have prices")
    for name, part in (
        ("2010 on", t),
        ("2010-2017", t[t.day < "2018"]),
        ("2018 on", t[t.day >= "2018"]),
    ):
        # Several stocks can join on one day, so the t value counts days, not stocks.
        d = part.groupby("day")["net_bp"].mean()
        print(
            f"{name}: {len(part)} trades on {len(d)} days, {part.net_bp.mean():+.1f} bp each after costs, middle {part.net_bp.median():+.1f}, won {(part.net_bp > 0).mean():.0%}, t {tstat(d):+.2f}"
        )
