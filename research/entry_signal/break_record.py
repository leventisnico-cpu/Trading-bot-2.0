"""After the close: record the failed-break trade (V1) on practice money. Places no orders. Rules: BREAK_RECORD.md.

python3 -W ignore -m research.entry_signal.break_record FOLDER
python3 -m research.entry_signal.break_record learn SPY_MINUTES   (once, writes break_model.json)
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from research.entry_signal.failed_breaks import KEEP, NOT_KNOWN, events
from research.entry_signal.sweeps import CENT, OUT, grid

MODEL = Path(__file__).with_name("break_model.json")
URL = "https://query1.finance.yahoo.com/v8/finance/chart/SPY?range=60d&interval=5m&includePrePost=true"
FIRST_DAY = "2027-01-04"
SIZE, START, FALL = 190_000.0, 100_000.0, 0.06


def learn(file: str) -> None:
    """Freeze the line model on all SPY prices in the file (the same sums as learned.line)."""
    a, days, pre = grid(file)
    t = events(a, pre, "B")
    x = t.drop(columns=[k for k in NOT_KNOWN if k in t])
    y = (t["gross"] / 1e4 / np.exp(t["unit"])).clip(-3, 3).to_numpy()
    m, s = x.mean(), x.std(ddof=0)
    s = s.where(s > 0, 1.0)
    z = ((x - m) / s).clip(-4, 4).fillna(0.0).to_numpy()
    w = np.linalg.solve(z.T @ z + len(z) * np.eye(z.shape[1]), z.T @ (y - y.mean()))
    model = {
        "learned": f"SPY {days[0].date()} to {days[-1].date()}, {len(t)} breaks",
        "inputs": list(x.columns),
        "mean": m.tolist(),
        "std": s.tolist(),
        "weight": w.tolist(),
        "base": float(y.mean()),
    }
    model["last"] = forecasts(t, model).tail(KEEP).round(6).tolist()
    MODEL.write_text(json.dumps(model, indent=1))


def forecasts(t: pd.DataFrame, model: dict) -> pd.Series:
    x = t[model["inputs"]]
    z = ((x - model["mean"]) / model["std"]).clip(-4, 4).fillna(0.0)
    return pd.Series(z.to_numpy() @ np.array(model["weight"]) + model["base"], t.index)


def bars(raw: dict) -> tuple[dict[str, np.ndarray], pd.DatetimeIndex, np.ndarray]:
    """Yahoo 5-minute bars as the day by minute tables `events` reads. Only finished, full sessions."""
    r = raw["chart"]["result"][0]
    q = pd.DataFrame(r["indicators"]["quote"][0])
    q.index = pd.DatetimeIndex(
        pd.to_datetime(r["timestamp"], unit="s", utc=True)
    ).tz_convert("America/New_York")
    q = q.dropna(subset=["close"])
    day = q.index.normalize().tz_localize(None)
    minute = np.asarray(q.index.hour * 60 + q.index.minute - 570)
    main = (minute >= 0) & (minute < 390) & (minute % 5 == 0)
    t = {
        k: q[k][main]
        .groupby([day[main], minute[main]])
        .first()
        .unstack()
        .reindex(columns=range(0, 390, 5))
        for k in ("open", "high", "low", "close", "volume")
    }
    # Sessions with a hole before 11:00 cannot be judged; short sessions are kept.
    full = t["close"].iloc[:, : OUT // 5 + 1].notna().all(axis=1)
    t = {k: v[full] for k, v in t.items()}
    close = t["close"].ffill(axis=1)
    early = (minute >= -330) & (minute < 0)
    g = q[early].groupby(day[early])
    pre = np.c_[
        g["high"].max().reindex(close.index), g["low"].min().reindex(close.index)
    ]
    n = len(close)
    out = {}
    for k in ("open", "high", "low", "close"):
        out[k] = np.repeat(t[k].fillna(close).to_numpy(), 5, axis=1)
    out["volume"] = np.zeros((n, 390))
    out["volume"][:, ::5] = t["volume"].fillna(0.0).to_numpy()
    return out, close.index, pre


def update(
    t: pd.DataFrame, days: pd.DatetimeIndex, model: dict, old: pd.DataFrame, first: str
) -> pd.DataFrame:
    """Forecasts of new days appended to the old ones, each with whether it is the day's trade."""
    t = t.assign(day=days[t["d"]].strftime("%Y-%m-%d"), forecast=forecasts(t, model))
    t = t[~t["day"].isin(old["day"])]
    past = [*model["last"], *old["forecast"]]
    taken: set[str] = set()
    trade = []
    for r in t.itertuples():
        bar = np.quantile(past[-KEEP:], 0.9)
        go = r.forecast > max(bar, 0.0) and r.day not in taken and r.day >= first
        if go:
            taken.add(r.day)
        trade.append(go)
        past.append(r.forecast)
    new = t[["day", "enter", "side", "forecast", "entry", "exit"]].assign(trade=trade)
    return pd.concat([x for x in (old, new) if len(x)], ignore_index=True)


def account(f: pd.DataFrame) -> pd.DataFrame:
    """The trades in dollars. Stops for good at a 6% fall from the best."""
    rows, equity, best = [], START, START
    for r in f[f["trade"].astype(bool)].itertuples():
        if equity <= best * (1 - FALL):
            break
        qty = int(SIZE / r.entry)
        pnl = r.side * qty * (r.exit - r.entry) - 2 * CENT * qty
        equity += pnl
        best = max(best, equity)
        at = 570 + int(r.enter)
        rows.append(
            {
                "day": r.day,
                "time": f"{at // 60}:{at % 60:02d}",
                "side": "long" if r.side > 0 else "short",
                "qty": qty,
                "entry": round(r.entry, 2),
                "exit": round(r.exit, 2),
                "pnl_usd": round(pnl, 2),
                "equity": round(equity, 2),
            }
        )
    return pd.DataFrame(rows)


def read(
    raw: dict, model: dict, old: pd.DataFrame, now: pd.Timestamp, first: str
) -> pd.DataFrame:
    a, days, pre = bars(raw)
    done = np.asarray(
        (days < now.normalize().tz_localize(None))
        | ((days == now.normalize().tz_localize(None)) & (now.hour >= 16))
    )
    a, days, pre = {k: v[done] for k, v in a.items()}, days[done], pre[done]
    t = events(a, pre, "B")
    d = t["d"].to_numpy()
    t["entry"], t["exit"] = a["open"][d, t["enter"]], a["open"][d, OUT]
    return update(t, days, model, old, first)


def main(folder: Path) -> None:
    got = subprocess.run(
        ["curl", "-s", "-m", "40", "-A", "Mozilla/5.0", URL],
        capture_output=True,
        check=False,
    )
    path = folder / "forecasts.csv"
    old = (
        pd.read_csv(path)
        if path.exists()
        else pd.DataFrame({"day": [], "forecast": []})
    )
    try:
        raw = json.loads(got.stdout)
        raw["chart"]["result"][0]["indicators"]["quote"][0]["close"]
    except (ValueError, KeyError, TypeError, IndexError):
        sys.exit("No usable prices came back. Nothing recorded.")
    now = pd.Timestamp.now(tz="America/New_York")
    f = read(raw, json.loads(MODEL.read_text()), old, now, FIRST_DAY)
    folder.mkdir(parents=True, exist_ok=True)
    f.to_csv(path, index=False)
    t = account(f)
    if len(t):
        t.to_csv(folder / "trades.csv", index=False)
        print(t.tail(3).to_string(index=False))
    print(
        f"{f['day'].nunique()} days read, {len(t)} trades recorded since {FIRST_DAY}."
    )


if __name__ == "__main__":
    if sys.argv[1] == "learn":
        learn(sys.argv[2])
    else:
        main(Path(sys.argv[1]))
