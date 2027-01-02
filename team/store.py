"""Hourly prices, kept as first seen. A finished hour is added once and never rewritten."""

import json
import time
import urllib.request
from pathlib import Path

import pandas as pd

import team

URL = "https://query1.finance.yahoo.com/v8/finance/chart/%s?interval=1h&range=%s"
COLUMNS = ["open", "high", "low", "close", "volume"]


def fetch(symbol, span, url=URL):
    for wait in (2, 5, 15, None):
        try:
            req = urllib.request.Request(url % (symbol, span), headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as f:
                return json.load(f)["chart"]["result"][0]
        except (OSError, ValueError, KeyError, TypeError):
            if wait is None:
                raise
            time.sleep(wait)


def finished(symbol, raw, now):
    """Complete hours only. Ten minutes of patience, because Yahoo's newest hour still moves."""
    b = pd.DataFrame(raw["indicators"]["quote"][0], pd.to_datetime(raw["timestamp"], unit="s", utc=True))[COLUMNS].dropna()
    b = b[~b.index.duplicated()].sort_index()
    if symbol in team.COINS:
        b = b[b.index.minute == 0]
    else:
        ny = b.index.tz_convert("America/New_York")
        b = b[(ny.minute == 30) & (ny.hour >= 9) & (ny.hour <= 15)]
    return b[team.bar_end(symbol, b.index) + pd.Timedelta(minutes=10) <= now]


def load(folder):
    out = {}
    for m in team.MARKETS:
        path = Path(folder) / (m + ".csv")
        if path.exists():
            b = pd.read_csv(path, index_col=0)
            b.index = pd.to_datetime(b.index, utc=True)
            out[m] = b.astype(float)
    return out


def refresh(folder, now):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    old = load(folder)
    for m in team.MARKETS:
        have = old.get(m)
        span = "730d" if have is None else "60d"
        new = finished(m, fetch(m, span), now)
        if have is not None:
            new = new[new.index > have.index[-1]]
            joined = have.index[-1:].append(new.index).to_series()
            if (joined.diff() > pd.Timedelta(days=5)).any():
                raise SystemExit("STOPPED: gap in %s prices after %s" % (m, have.index[-1]))
        new.to_csv(folder / (m + ".csv"), mode="w" if have is None else "a", header=have is None)
    return load(folder)
