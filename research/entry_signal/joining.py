"""Short a stock on its last trading day before it joins an index. Rules: JOINING_RULES.md. Places no orders.

python3 -m research.entry_signal.joining check HISTORY_CSV PRICE_FOLDER
python3 -m research.entry_signal.joining record ADDITIONS_CSV OUT_FILE

ADDITIONS_CSV has the columns announced, joins, stock, skip (a reason, or empty).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from research.entry_signal.entry_check import at_times
from research.entry_signal.index_run import trades
from research.entry_signal.run import tstat
from research.stock_day import daily
from research.stock_day.run import load

FIRST_JOIN = pd.Timestamp("2027-01-05")
OPEN, EARLY = 570, 575


def fresh(history: pd.DataFrame, used: pd.DataFrame) -> pd.DataFrame:
    """Additions from 2008 on that did not join the S&P 500 within 5 days."""
    h = history.assign(date=pd.to_datetime(history["opt_in"]), added=history["symbol"])
    h = h[h["date"] >= "2008"]
    s = used.assign(date=pd.to_datetime(used["date"]))
    near = [
        bool(((s["added"] == n) & ((s["date"] - d).abs().dt.days <= 5)).any())
        for d, n in zip(h["date"], h["added"], strict=True)
    ]
    return h[~np.array(near, dtype=bool)]


def lines(adds: pd.DataFrame, px: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """One line per addition: the short's gain in bp against SPY, before costs, from each entry."""
    sessions = px[OPEN]["SPY"].dropna().index
    rows = []
    for a in adds.itertuples():
        joins = pd.Timestamp(a.joins)
        before = sessions[sessions < joins]
        # Wait until the stock has joined: only then is the last day before it known and complete.
        if joins < FIRST_JOIN or not len(before) or sessions[-1] < joins:
            continue
        d = before[-1]
        row = {"day": d.strftime("%Y-%m-%d"), "stock": a.stock, "note": ""}
        # 15:55 on a full day, 12:55 on a short one.
        last = 955 if pd.notna(px[955]["SPY"].get(d)) else 775
        if isinstance(a.skip, str) and a.skip:
            row["note"] = a.skip
        elif pd.Timestamp(a.announced) >= d:
            row["note"] = "announced too late"
        elif a.stock not in px[OPEN]:
            print(f"{a.stock}: no prices came back, not recorded yet")
            continue
        elif any(pd.isna(px[t][a.stock].get(d)) for t in (OPEN, EARLY, last)):
            row["note"] = "no price"
        else:
            for name, t in (("open", OPEN), ("0935", EARLY)):
                move = px[last].loc[d] / px[t].loc[d] - 1
                row[f"bp_{name}"] = round((move["SPY"] - move[a.stock]) * 1e4, 1)
        rows.append(row)
    return pd.DataFrame(rows, columns=["day", "stock", "bp_open", "bp_0935", "note"])


def record(additions: Path, out: Path) -> None:
    adds = pd.read_csv(additions, dtype=str)
    old = pd.read_csv(out) if out.exists() else pd.DataFrame({"day": [], "stock": []})
    names = daily.NAMES
    daily.NAMES = ["SPY", *sorted(set(adds["stock"]))]
    with tempfile.TemporaryDirectory() as tmp:
        daily.fetch(Path(tmp) / "m5", "60d", "5m")
        px = at_times(str(Path(tmp) / "m5"), 5, [OPEN, EARLY, 775, 955])
    daily.NAMES = names
    if "SPY" not in px[OPEN]:
        sys.exit("No SPY prices came back. Nothing recorded.")
    new = lines(adds, px)
    seen = set(zip(old["day"], old["stock"], strict=True))
    new = new[
        [(d, s) not in seen for d, s in zip(new["day"], new["stock"], strict=True)]
    ]
    if len(new):
        out.parent.mkdir(parents=True, exist_ok=True)
        pd.concat([x for x in (old, new) if len(x)]).to_csv(out, index=False)
    every = (
        pd.concat([x for x in (old, new) if len(x)]) if len(old) or len(new) else new
    )
    print(f"{len(new)} new lines, {len(every)} in all.")
    if len(every) and every["bp_0935"].notna().any():
        net = every.dropna(subset=["bp_0935"]).groupby("day")["bp_0935"].mean() - 10
        print(
            f"{every['bp_0935'].notna().sum()} trades, {net.mean():+.1f} bp a day after costs at 9:35"
        )


def check(history: str, prices: str) -> None:
    here = Path(__file__).parent
    adds = fresh(pd.read_csv(history), pd.read_csv(here / "index_additions.csv"))
    t = trades(load(prices), adds, cost=0.0)
    gain = -t.set_index("day")["net_bp"] - 10
    by_day = gain.groupby(level=0).mean()
    print(
        f"{len(t)} of {len(adds)} additions have prices, {len(by_day)} days: short {gain.mean():+.1f} bp each after costs, "
        f"middle {gain.median():+.1f}, won {(gain > 0).mean():.0%}, t {tstat(by_day):+.2f}"
    )


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check(sys.argv[2], sys.argv[3])
    else:
        record(Path(sys.argv[2]), Path(sys.argv[3]))
