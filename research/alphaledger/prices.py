"""Free currency prices from Yahoo's public chart feed, with bad ticks removed."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import pandas as pd

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{s}=X?{q}"


def fetch(symbol: str, kind: str, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{symbol}-{kind}.json"
    if not f.exists():
        q = "range=730d&interval=1h" if kind == "1h" else f"period1=0&period2={int(time.time())}&interval=1d"
        req = urllib.request.Request(URL.format(s=symbol, q=q), headers={"User-Agent": "Mozilla/5.0"})
        f.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    return f


def load(symbol: str, kind: str, folder: Path) -> pd.DataFrame:
    r = json.loads(fetch(symbol, kind, folder).read_text())["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    d = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")},
                     index=pd.to_datetime(r["timestamp"], unit="s")).dropna()
    d = d[~d.index.duplicated()]
    if kind == "1d":
        # Yahoo stamps a day at midnight London time, which is 23:00 UTC the day before in summer
        d.index = (d.index + pd.Timedelta(hours=2)).normalize()
        d = d[~d.index.duplicated()]
    return clean(d, 0.04 if kind == "1d" else 0.015)


def clean(d: pd.DataFrame, limit: float) -> pd.DataFrame:
    """Drop closes far from their neighbours; cut highs and lows that no neighbour supports."""
    mid = d.close.rolling(5, center=True, min_periods=3).median()
    d = d[(d.close / mid - 1).abs() <= limit].copy()
    hi, lo = d[["open", "close"]].max(axis=1), d[["open", "close"]].min(axis=1)
    d["high"] = d.high.clip(lower=hi, upper=hi * (1 + limit))
    d["low"] = d.low.clip(upper=lo, lower=lo * (1 - limit))
    return d
