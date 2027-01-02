"""After the close: record the industry-adjusted gap fade (I in RULES.md) at two entry prices. Places no orders.

python3 -W ignore -m research.entry_signal.daily OUT_FILE
One line a day: the same trades from the opening price and from 9:35, before costs. Recorded days are never changed.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from research.entry_signal.entry_check import at_times
from research.entry_signal.run import FUNDS, account, signals
from research.stock_day import daily

FIRST_DAY = "2027-01-04"
OPEN, EARLY, LAST = 570, 575, 955


def lines(side: pd.DataFrame, px: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """Trades, average move in bp and account result for each entry, using only stocks with all three prices."""
    moves = {a: px[LAST] / px[a] - 1 for a in (OPEN, EARLY)}
    seen = moves[OPEN].notna() & moves[EARLY].notna()
    index = moves[OPEN].index
    s = side.reindex(index=index, columns=seen.columns).where(seen, 0.0).fillna(0.0)
    s = s.drop(columns="SPY")
    out = pd.DataFrame({"trades": s.abs().sum(axis=1).astype(int)})
    for name, a in (("open", OPEN), ("0935", EARLY)):
        m = moves[a].copy()
        spy = m.pop("SPY")
        excess = (s * m.sub(spy, axis=0)).where(s != 0)
        out[f"bp_{name}"] = (excess.mean(axis=1) * 1e4).round(2)
        out[f"account_pct_{name}"] = (account(s, m, spy, 0.0) * 100).round(4)
    out.index.name = "day"
    return out[seen["SPY"]]


def main(out: Path) -> None:
    names = daily.NAMES
    old = pd.read_csv(out) if out.exists() else pd.DataFrame({"day": []})
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        got = [daily.fetch(t / "daily", "2y", "1d"), daily.fetch(t / "m5", "60d", "5m")]
        daily.NAMES = [*FUNDS, "%5EVIX"]
        funds = daily.fetch(t / "funds", "2y", "1d")
        daily.NAMES = names
        if min(got) < 0.9 * len(names) or funds < len(FUNDS) + 1:
            sys.exit(f"Too few prices came back ({got}, {funds}). Nothing recorded.")
        (t / "funds/%5EVIX.json").rename(t / "funds/^VIX.json")
        side = signals(str(t / "daily"), str(t / "funds"))[0]["I"]
        new = lines(side, at_times(str(t / "m5"), 5, [OPEN, EARLY, LAST]))
    now = pd.Timestamp.now(tz="America/New_York")
    done = new.index < np.datetime64(now.date())
    if now.hour >= 16:
        done |= new.index == np.datetime64(now.date())
    new = new[done & (new.index >= FIRST_DAY)].reset_index()
    new["day"] = new["day"].dt.strftime("%Y-%m-%d")
    new = new[~new["day"].isin(old["day"])]
    if len(new):
        out.parent.mkdir(parents=True, exist_ok=True)
        pd.concat([x for x in (old, new) if len(x)]).to_csv(out, index=False)
    print(f"{len(new)} new days recorded, {len(old) + len(new)} in all.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
