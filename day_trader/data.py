"""Five-minute bars from Yahoo's free chart endpoint, grouped into New York sessions."""

import datetime
import gzip
import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .skill import entry as E

STEP = 300
FULL = 78
URL = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=60d&interval=5m"


def universe(path=None):
    """{symbol: sector}"""
    text = (Path(path) if path else Path(__file__).with_name("universe.csv")).read_text()
    return dict(line.split(",", 1) for line in text.split("\n") if line)


def fetch(symbols, cache, workers=4):
    """Download each symbol once into `cache`. Returns the symbols that failed."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)

    def one(sym):
        out = cache / (sym + ".json.gz")
        if out.exists():
            return None
        for wait in (3, 10, 30, 0):
            try:
                req = urllib.request.Request(URL % E.yahoo_symbol(sym), headers={"User-Agent": "Mozilla/5.0"})
                body = urllib.request.urlopen(req, timeout=30).read()
                E.parse_chart(body.decode(), sym)
                out.write_bytes(gzip.compress(body))
                return None
            except (urllib.error.URLError, TimeoutError, E.EntryError):
                time.sleep(wait)
        return sym

    with ThreadPoolExecutor(workers) as pool:
        return [s for s in pool.map(one, symbols) if s]


def sessions(chart):
    """{date: {slot: bar}} for regular hours. Slot 0 is the 09:30 bar."""
    days = {}
    for b in chart["bars"]:
        if b["t"] % STEP:
            continue
        et = E.to_eastern(E.utc_of(b["t"]))
        slot = (et.hour * 60 + et.minute - 570) // 5
        if 0 <= slot < FULL:
            days.setdefault(et.date().isoformat(), {})[slot] = b
    return days


def load(symbols, cache):
    """{symbol: {date: {slot: bar}}}"""
    out = {}
    for sym in symbols:
        path = Path(cache) / (sym + ".json.gz")
        if path.exists():
            out[sym] = sessions(E.parse_chart(gzip.decompress(path.read_bytes()).decode(), sym))
    return out


def full_day(day):
    """A normal 09:30-16:00 session. Early closes and holidays are not traded."""
    d = datetime.date.fromisoformat(day)
    return E.trading_day(d)[0] and E.session(d)[1] == E.CLOSE
