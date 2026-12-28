"""Practice futures book: prices in, positions and results out. Rules in RULES.md.

Usage: python -m quant_paper.book STATE_DIR

Each run marks every finished trading day since the last run, in order, so a missed
run changes nothing. All money here is made up and there is no broker connection.
"""

import csv
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from quant_paper.markets import MARKETS, Market

CAPITAL = 1_000_000
TARGET_VOL = 0.10
YEAR = 252
MIN_CARRY_DAYS = 40
START = date(2026, 12, 28)  # first practice trades are filled at this close
STOP_FALL = 0.20
NEW_YORK = ZoneInfo("America/New_York")
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=2y&interval=1d"

Prices = dict[str, pd.Series]


def fetch(symbol: str, now: datetime) -> pd.Series:
    """Finished daily closes for one symbol; empty if the source does not list it."""
    request = urllib.request.Request(URL.format(symbol), headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            chart = json.load(reply)["chart"]["result"][0]
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return pd.Series(dtype=float)
        raise
    closes = {}
    for stamp, close in zip(chart.get("timestamp", []), chart["indicators"]["quote"][0].get("close", []), strict=True):
        day = datetime.fromtimestamp(stamp, UTC).astimezone(NEW_YORK).date()
        if close is not None:
            closes[pd.Timestamp(day)] = float(close)
    # The source keeps moving a day's close with the evening session, so wait for the next day.
    last = now.astimezone(NEW_YORK).date() - timedelta(days=1)
    series = pd.Series(closes, dtype=float)
    return series[series.index <= pd.Timestamp(last)] if len(series) else series


def symbols_needed(first: date, last: date) -> set[str]:
    needed = set()
    for m in MARKETS.values():
        needed.add(m.front)
        for contract in {m.held(first - timedelta(days=7)), m.held(first), m.held(last)}:
            needed |= {m.symbol(contract), m.symbol(m.later(contract))}
    return needed


def trading_days(prices: Prices) -> pd.DatetimeIndex:
    """Days on which at least half the front-month series have a close."""
    fronts = pd.DataFrame({k: prices[m.front] for k, m in MARKETS.items() if m.front in prices})
    return fronts.index[fronts.notna().sum(axis=1) >= len(MARKETS) / 2]


def changes(m: Market, contract: int, prices: Prices, days: pd.DatetimeIndex) -> pd.Series:
    """Daily dollar change per contract, using the front month before the contract traded."""
    own = prices.get(m.symbol(contract), pd.Series(dtype=float)).diff().dropna()
    front = prices[m.front].diff().dropna()
    if len(own):
        front = front[front.index < own.index[0]]
    level = pd.concat([front, own]).cumsum()
    return level.reindex(days, method="ffill", limit=5).diff() * m.point


def carry(m: Market, contract: int, prices: Prices, days: pd.DatetimeIndex) -> float:
    """Average yearly carry over volatility across the past year, from -1 to +1."""
    later = m.later(contract)
    near = prices.get(m.symbol(contract), pd.Series(dtype=float))
    pair = pd.DataFrame({"near": near, "far": prices.get(m.symbol(later), pd.Series(dtype=float))})
    pair = pair.reindex(days[-YEAR:]).dropna()
    if len(pair) < MIN_CARRY_DAYS:
        return np.nan
    gap = later // 100 - contract // 100 + (later % 100 - contract % 100) / 12
    vol = changes(m, contract, prices, days).rolling(60).std() / m.point * np.sqrt(YEAR)
    ratio = (pair["near"] - pair["far"]) / gap / vol.reindex(pair.index)
    return float(np.clip(ratio.mean(), -1, 1))


def scaled(signal: pd.Series, change: pd.DataFrame) -> pd.Series:
    """Contracts, not rounded, for one signal scaled to the volatility target."""
    window = change.iloc[-YEAR:]
    vol = change.iloc[-60:].std() * np.sqrt(YEAR)
    ok = [
        k for k in change if len(window) == YEAR and window[k].notna().all() and vol[k] > 0 and np.isfinite(signal[k])
    ]
    out = pd.Series(0.0, index=change.columns)
    raw = (signal[ok] / vol[ok]).to_numpy()
    if len(ok) == 0:
        return out
    risk = np.sqrt(raw @ (window[ok].cov().to_numpy() * YEAR) @ raw)
    if risk > 0:
        out[ok] = raw * TARGET_VOL * CAPITAL / risk
    return out


def decide(prices: Prices, day: pd.Timestamp) -> tuple[pd.Series, pd.DataFrame]:
    """Whole contracts to hold, using closes up to and including `day` only."""
    known = {s: p[p.index <= day] for s, p in prices.items()}
    days = trading_days(known)
    held = {k: m.held(day.date()) for k, m in MARKETS.items()}
    change = pd.DataFrame({k: changes(m, held[k], known, days) for k, m in MARKETS.items()})
    trend = sum(np.sign(change.rolling(n).sum().iloc[-1]) for n in (21, 63, 252)) / 3
    slope = pd.Series({k: carry(m, held[k], known, days) for k, m in MARKETS.items()})
    size = np.round((scaled(trend, change) + scaled(slope, change)) / 2).astype(int)
    return size, pd.DataFrame({"trend": trend, "carry": slope, "contracts": size})


def new_state() -> dict:
    return {"profit": 0.0, "peak": 0.0, "last_day": None, "positions": {}, "targets": {}, "stopped": False}


def step(state: dict, prices: Prices, day: pd.Timestamp, previous: pd.Timestamp) -> tuple[dict, list[dict]]:
    """Mark the book at the close of `day`, then trade what is due at that close."""

    def close(m: Market, contract: int) -> float | None:
        series = prices.get(m.symbol(contract))
        return float(series[day]) if series is not None and day in series.index else None

    gain = 0.0
    for k, p in state["positions"].items():
        price = close(MARKETS[k], p["contract"])
        if price is not None:
            gain += p["n"] * (price - p["mark"]) * MARKETS[k].point
            p["mark"] = price

    if state["last_day"] is None or day.month != previous.month:
        state["targets"] = {k: int(v) for k, v in decide(prices, previous)[0].items()}
    if state["stopped"]:
        state["targets"] = dict.fromkeys(MARKETS, 0)

    trades, cost = [], 0.0
    for k, m in MARKETS.items():
        old = state["positions"].get(k)
        n_old = old["n"] if old else 0
        n_new = state["targets"].get(k, n_old)
        contract = m.held(day.date())
        rolling = n_old != 0 and old["contract"] != contract
        if n_new == n_old and not rolling:
            state["targets"].pop(k, None)
            continue
        price = close(m, contract)
        price_old = close(m, old["contract"]) if n_old else price
        if price is None or price_old is None:
            continue  # no close today: try again at the next one
        orders = [(old["contract"], -n_old, price_old), (contract, n_new, price)] if rolling else []
        orders = orders or [(contract if not n_old else old["contract"], n_new - n_old, price)]
        for c, n, at in orders:
            if n:
                cost += abs(n) * m.cost
                trades.append({"day": str(day.date()), "market": k, "contract": c, "n": n, "price": at})
        state["positions"][k] = {"n": n_new, "contract": contract, "mark": price}
        if n_new == 0:
            del state["positions"][k]
        state["targets"].pop(k, None)

    state["profit"] += gain - cost
    state["peak"] = max(state["peak"], state["profit"])
    state["last_day"] = str(day.date())
    if state["peak"] - state["profit"] >= STOP_FALL * CAPITAL:
        state["stopped"] = True
    row = {"day": state["last_day"], "gain": round(gain, 2), "cost": round(cost, 2), "profit": round(state["profit"], 2)}
    return row, trades


def append(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    fresh = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        if fresh:
            writer.writeheader()
        writer.writerows(rows)


def summary(folder: Path, state: dict) -> str:
    log = pd.read_csv(folder / "days.csv")
    r = (log["gain"] - log["cost"]) / CAPITAL
    curve = r.cumsum()
    fall = (curve.cummax().clip(lower=0) - curve).max()
    lines = [
        f"Practice book at the close of {state['last_day']} ({len(log)} trading days)",
        f"Result {100 * curve.iloc[-1]:+.2f}%, worst fall {100 * fall:.2f}%, costs {100 * log['cost'].sum() / CAPITAL:.3f}%",
    ]
    if len(log) >= 60 and r.std() > 0:
        lines.append(f"Sharpe so far {r.mean() / r.std() * np.sqrt(YEAR):.2f} (needs 24 months before it is judged)")
    closed = bool((r <= -0.05).any() or (curve <= -0.10).any())
    lines.append(f"A funded account with 5% daily and 10% total limits would be {'CLOSED' if closed else 'open'}")
    if state["stopped"]:
        lines.append("STOPPED: fell 20% from its peak. The test has failed.")
    waiting = {k: n for k, n in state["targets"].items()}
    if waiting:
        lines.append(f"Waiting for a price: {waiting}")
    lines.append("")
    for k, p in sorted(state["positions"].items()):
        value = 100 * p["n"] * p["mark"] * MARKETS[k].point / CAPITAL
        lines.append(f"{k:8} {p['n']:+4d}  {p['contract']}  at {p['mark']:.6g}  {value:+.0f}% of account")
    return "\n".join(lines)


def run(folder: Path, prices: Prices) -> str:
    """Process every new trading day and save. State is written last."""
    path = folder / "state.json"
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else new_state()
    days = trading_days(prices)
    after = pd.Timestamp(state["last_day"]) if state["last_day"] else pd.Timestamp(START) - pd.Timedelta(days=1)
    rows, trades = [], []
    for day in days[days > after]:
        row, done = step(state, prices, day, days[days < day][-1])
        rows.append(row)
        trades += done
    if not rows:
        return "No new trading day.\n" + (summary(folder, state) if path.exists() else "The book has not started.")
    append(folder / "days.csv", rows)
    append(folder / "trades.csv", trades)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=1), encoding="utf-8")
    temporary.replace(path)
    return summary(folder, state)


def main() -> None:
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC)
    path = folder / "state.json"
    first = START
    if path.exists():
        first = date.fromisoformat(json.loads(path.read_text(encoding="utf-8"))["last_day"])
    names = sorted(symbols_needed(first, now.astimezone(NEW_YORK).date()))
    with ThreadPoolExecutor(4) as pool:
        prices = dict(zip(names, pool.map(lambda s: fetch(s, now), names), strict=True))
    empty = [s for s in names if prices[s].empty]
    if empty:
        print("Not listed at the source:", ", ".join(empty))
    if "--preview" in sys.argv:
        day = trading_days(prices)[-1]
        print(f"Decision on the close of {day.date()}, nothing saved")
        print(decide(prices, day)[1].round(2).to_string())
        return
    print(run(folder, prices))


if __name__ == "__main__":
    main()
