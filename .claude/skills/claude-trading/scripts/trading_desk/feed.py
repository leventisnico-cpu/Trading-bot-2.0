"""Prices for the agents: Yahoo's free chart endpoint, saved in the desk folder.

Quotes carry the time the exchange gave, so a delayed or closed-market price is
refused by the agents that need a fresh one instead of passing as current.
"""
from __future__ import annotations

import csv
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, time, timedelta, timezone

from .common import NY, Bars, Desk, DeskError, is_coin, load_bars, load_json

URL = "https://query1.finance.yahoo.com/v8/finance/chart/"


def download(symbol: str, query: str) -> dict:
    url = f"{URL}{urllib.parse.quote(symbol)}?{query}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)["chart"]["result"][0]
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError, IndexError) as exc:
        raise DeskError(f"no prices for {symbol} from Yahoo: {exc}") from exc


def daily_rows(raw: dict, now: datetime, coin: bool = False) -> list[tuple]:
    """Finished sessions only: today's bar is still moving until the close.
    A coin's day runs from midnight to midnight UTC, so today's is never finished."""
    zone = timezone.utc if coin else NY
    q, today = raw["indicators"]["quote"][0], now.astimezone(zone).date()
    finished = not coin and now.astimezone(NY).time() >= time(16, 15)
    rows = []
    for i, t in enumerate(raw["timestamp"]):
        day = datetime.fromtimestamp(t, zone).date()
        if day > today or (day == today and not finished):
            continue
        o, h, l, c = (q[k][i] for k in ("open", "high", "low", "close"))
        if None in (o, h, l, c):
            continue
        # Yahoo rounds each field on its own, so the extremes can miss by a hair.
        rows.append((day.isoformat(), o, max(o, h, l, c), min(o, h, l, c), c))
    return rows


def latest_quote(raw: dict, last_close: float, last_day: str, coin: bool = False) -> dict:
    """The newest traded price, pre-market included, against the last finished close."""
    closes = raw["indicators"]["quote"][0].get("close") or []
    ticks = [(t, c) for t, c in zip(raw.get("timestamp") or [], closes) if c is not None]
    meta = raw["meta"]
    t, price = max(ticks + [(meta["regularMarketTime"], meta["regularMarketPrice"])])
    asof = datetime.fromtimestamp(t, NY)
    if coin:                          # a gap in the history must not pass as a one-day move
        yesterday = asof.astimezone(timezone.utc).date() - timedelta(days=1)
        prev = last_close if date.fromisoformat(last_day) == yesterday else None
    else:
        prev = last_close if last_day < asof.date().isoformat() else meta.get("previousClose")
    return {"price": round(price, 4), "prev_close": round(prev, 4) if prev else None,
            "asof": asof.isoformat(), "source": "Yahoo Finance chart"}


def refresh(desk: Desk, symbols: list[str], now: datetime, get=download) -> dict:
    """Fetch history and a quote for each symbol. A failure is named, and the
    old quote is dropped so nobody mistakes it for a new one."""
    folder = desk.path("bars")
    folder.mkdir(parents=True, exist_ok=True)
    quotes, failed = {}, []
    for sym in symbols:
        try:
            rows = daily_rows(get(sym, "period1=0&period2=9999999999&interval=1d"), now, is_coin(sym))
            if len(rows) < 2:
                raise DeskError(f"no price history for {sym}")
            quotes[sym] = latest_quote(get(sym, "range=1d&interval=5m&includePrePost=true"), rows[-1][4], rows[-1][0],
                                       is_coin(sym))
            with open(folder / f"{sym}.csv", "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows([("date", "open", "high", "low", "close"), *rows])
        except (DeskError, KeyError, TypeError, IndexError, ValueError) as exc:
            failed.append({"symbol": sym, "why": str(exc)})
    desk.path("quotes.json").write_text(json.dumps(quotes, indent=2) + "\n", encoding="utf-8")
    return {"quotes": quotes, "failed": failed}


def quotes(desk: Desk) -> dict:
    path = desk.path("quotes.json")
    return load_json(path) if path.exists() else {}


def history(desk: Desk, symbol: str) -> Bars | None:
    path = desk.path("bars", f"{symbol}.csv")
    return load_bars(path, symbol) if path.exists() else None
