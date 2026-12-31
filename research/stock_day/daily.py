"""After the close: fetch real prices and add each finished day to the practice account. Places no orders.

python3 -m research.stock_day.daily OUT_FOLDER
Days already recorded are never changed. Missed days are caught up, as far back as 5-minute prices go (60 days).
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from research.stock_day.practice import START, book, trades

FIRST_DAY = "2026-12-31"
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range={}&interval={}"
NAMES = (Path(__file__).parent / "stocks.txt").read_text().split()


def fetch(folder: Path, span: str, step: str) -> int:
    def one(name: str) -> bool:
        target = folder / f"{name}.json"
        for _ in range(3):
            subprocess.run(
                [
                    "curl",
                    "-s",
                    "-m",
                    "30",
                    "-A",
                    "Mozilla/5.0",
                    URL.format(name, span, step),
                    "-o",
                    str(target),
                ],
                check=False,
            )
            if target.exists() and target.stat().st_size > 5000:
                return True
        return False

    folder.mkdir()
    with ThreadPoolExecutor(8) as pool:
        return sum(pool.map(one, NAMES))


def add_days(
    old_trades: pd.DataFrame,
    old_days: pd.DataFrame,
    new: pd.DataFrame,
    sessions: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Append market days after the last recorded one, days without a trade included."""
    recorded = str(old_days["day"].iloc[-1]) if len(old_days) else ""
    equity = float(old_days["account"].iloc[-1]) if len(old_days) else START
    all_trades, all_days = [old_trades], [old_days]
    for day in sorted(s for s in sessions if s > recorded):
        today = new[new["day"].astype(str) == day] if len(new) else new
        if len(today):
            t, d = book(today, equity)
            all_trades.append(t.round(4))
        else:
            d = pd.DataFrame(
                [{"day": day, "trades": 0, "won": 0, "profit": 0.0, "account": equity}]
            )
        equity = round(float(d["account"].iloc[-1]), 2)
        all_days.append(d.round(2))
    return pd.concat([x for x in all_trades if len(x)] or [old_trades]), pd.concat(
        [x for x in all_days if len(x)] or [old_days]
    )


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        counts = [
            fetch(Path(tmp) / "daily", "1y", "1d"),
            fetch(Path(tmp) / "minutes", "60d", "5m"),
        ]
        if min(counts) < 0.9 * len(NAMES):
            sys.exit(
                f"Too few prices came back ({counts} of {len(NAMES)}). Nothing recorded, run again later."
            )
        now = pd.Timestamp.now(tz="America/New_York")
        new = trades(f"{tmp}/daily", f"{tmp}/minutes", FIRST_DAY)
    sessions = [d for d in new.attrs["days"] if d < str(now.date()) or now.hour >= 16]
    old = [
        pd.read_csv(out / f) if (out / f).exists() else pd.DataFrame()
        for f in ("trades.csv", "days.csv")
    ]
    t, d = add_days(old[0], old[1], new, sessions)
    if len(d) == len(old[1]):
        print("No new finished day.")
        return
    t.to_csv(out / "trades.csv", index=False)
    d.to_csv(out / "days.csv", index=False)
    print(d.tail(5).to_string(index=False))
    fall = 1 - (d["account"] / d["account"].cummax().clip(lower=START)).min()
    print(
        f"{len(d)} days, {int(d.trades.sum())} trades, account ${d.account.iloc[-1]:,.0f}, largest fall {fall:.1%}"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
