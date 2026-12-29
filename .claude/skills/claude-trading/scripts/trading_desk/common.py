"""Shared plumbing: desk home, rules, append-only logs, time, price bars.

Standard library only, so the skill runs anywhere Python 3.11+ does.
Everything fails closed: unreadable rules, logs or prices raise DeskError.
"""
from __future__ import annotations

import csv
import json
import math
import os
import tomllib
from dataclasses import dataclass, replace
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
ASSETS = Path(__file__).resolve().parents[2] / "assets"


class DeskError(Exception):
    """Refuse and explain. Never caught-and-continued."""


# ---------------------------------------------------------------- time
def parse_ts(text: str) -> datetime:
    """ISO-8601 with an explicit offset, returned in New York time."""
    try:
        ts = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError as exc:
        raise DeskError(f"not an ISO timestamp: {text!r}") from exc
    if ts.tzinfo is None:
        raise DeskError(f"timestamp needs a UTC offset (e.g. -05:00): {text!r}")
    return ts.astimezone(NY)


def now_ny(override: str | None = None) -> datetime:
    return parse_ts(override) if override else datetime.now(NY)


def session_bucket(ts: datetime) -> str:
    t = ts.astimezone(NY).time()
    if t < time(9, 30):
        return "pre-market"
    if t < time(11):
        return "open"
    if t < time(14):
        return "midday"
    if t < time(16):
        return "close"
    return "after-hours"


# ---------------------------------------------------------------- desk home
class Desk:
    def __init__(self, home: str | Path | None = None):
        self.home = Path(home or os.environ.get("TRADING_DESK_HOME") or "desk")

    def path(self, *parts: str) -> Path:
        return self.home.joinpath(*parts)

    def init(self, equity: float = 0) -> bool:
        """Create the desk; an existing rules file is never overwritten."""
        for sub in ("plans", "journal"):
            self.path(sub).mkdir(parents=True, exist_ok=True)
        ignore = self.path(".gitignore")
        if not ignore.exists():
            # Account size and trades are private; repos are often public.
            ignore.write_text("*\n")
        rules = self.path("rules.toml")
        if rules.exists():
            return False
        text = (ASSETS / "rules.toml").read_text(encoding="utf-8")
        rules.write_text(text.replace("equity = 0 ", f"equity = {equity:g} ", 1), encoding="utf-8")
        return True

    def rules(self) -> dict:
        path = self.path("rules.toml")
        if not path.exists():
            raise DeskError(f"no rules at {path}; run `desk.py init` first")
        try:
            rules = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise DeskError(f"{path} is not valid TOML: {exc}") from exc
        validate_rules(rules)
        return rules

    def append(self, log: str, record: dict) -> None:
        path = self.path(f"{log}.jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def read(self, log: str) -> list[dict]:
        path = self.path(f"{log}.jsonl")
        if not path.exists():
            return []
        out = []
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as exc:
                # Skipping it could hide a loss and un-trip a limit.
                raise DeskError(f"{path}:{n} is corrupt; repair it by hand") from exc
        return out


def validate_rules(rules: dict) -> None:
    """Every key in the shipped template must exist, with a sane value."""
    template = tomllib.loads((ASSETS / "rules.toml").read_text(encoding="utf-8"))
    for section, keys in template.items():
        for key, sample in keys.items():
            if key not in rules.get(section, {}):
                raise DeskError(f"rules.toml is missing [{section}] {key}")
            value = rules[section][key]
            if isinstance(sample, bool):
                if not isinstance(value, bool):
                    raise DeskError(f"[{section}] {key} must be true or false")
            elif isinstance(sample, (int, float)):
                if isinstance(value, bool) or not isinstance(value, (int, float)) \
                        or not math.isfinite(value) or value < 0:
                    raise DeskError(f"[{section}] {key} must be a number >= 0")
                may_be_zero = section in ("costs", "coins", "news") and key != "share_step" or key == "equity"
                if value == 0 and not may_be_zero:
                    raise DeskError(f"[{section}] {key} must be greater than 0")
            elif not isinstance(value, type(sample)):
                raise DeskError(f"[{section}] {key} has the wrong type")
    if not rules["universe"]["symbols"]:
        raise DeskError("[universe] symbols is empty")
    ev = rules["evidence"]
    if ev["alpha"] >= 0.5 or ev["recent_fraction"] >= 1:
        raise DeskError("[evidence] alpha must be < 0.5 and recent_fraction < 1")


def number(value, name: str) -> float:
    """A finite positive number, or DeskError."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or value <= 0:
        raise DeskError(f"{name} must be a positive number, got {value!r}")
    return float(value)


def load_json(path: str | Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DeskError(f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise DeskError(f"{path} is not valid JSON: {exc}") from exc


# ---------------------------------------------------------------- costs
def is_coin(symbol) -> bool:
    """Coins trade day and night, in fractions, and their day ends at midnight UTC."""
    return str(symbol).upper().endswith("-USD")


def rules_for(rules: dict, symbol) -> dict:
    """The rules with the coin size step and costs in place when the symbol is a coin."""
    if not is_coin(symbol):
        return rules
    costs = dict(rules["coins"])
    step = costs.pop("share_step")
    return {**rules, "account": {**rules["account"], "share_step": step}, "costs": costs}


def commission(rules: dict, shares: float, price: float) -> float:
    """One order. Use rules_for() first."""
    c = rules["costs"]
    if not shares:
        return 0.0
    return max(c["commission_min"], c["commission_per_share"] * shares) \
        + c.get("commission_bps", 0.0) / 1e4 * shares * price


def slip_fraction(rules: dict) -> float:
    """Half spread plus slippage, per side, as a fraction of price."""
    c = rules["costs"]
    return (c["spread_bps"] / 2 + c["slippage_bps"]) / 1e4


def round_trip_cost(rules: dict, shares: float, price: float) -> float:
    return 2 * (commission(rules, shares, price) + slip_fraction(rules) * shares * price)


# ---------------------------------------------------------------- bars
@dataclass(frozen=True)
class Bar:
    ts: datetime
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class Bars:
    rows: list[Bar]
    close_only: bool
    intraday: bool


def load_bars(path: str | Path, symbol: str | None = None) -> Bars:
    """Read an OHLC CSV, or a wide close-only CSV with one column per symbol."""
    path = Path(path)
    if not path.exists():
        raise DeskError(f"price file not found: {path}")
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = {c.strip().lower(): c for c in reader.fieldnames or []}
        tcol = next((cols[c] for c in ("timestamp", "datetime", "date", "time", "t") if c in cols), None)
        if tcol is None:
            raise DeskError(f"{path}: no date/timestamp column")
        ohlc = [cols.get(c) for c in ("open", "high", "low", "close")]
        close_only = None in ohlc
        if close_only:
            wanted = (symbol or "close").lower()
            if wanted not in cols:
                raise DeskError(f"{path}: needs open,high,low,close columns, or a {symbol or 'close'} column")
            ohlc = [cols[wanted]] * 4
        rows = []
        for n, raw in enumerate(reader, 2):
            if close_only and not (raw[ohlc[0]] or "").strip():
                if rows:
                    raise DeskError(f"{path}:{n}: price missing inside the series")
                continue  # before the symbol's first price
            try:
                o, h, l, c = (float(raw[k]) for k in ohlc)
                ts = datetime.fromisoformat(raw[tcol].strip().replace("Z", "+00:00"))
            except (ValueError, TypeError) as exc:
                raise DeskError(f"{path}:{n}: unreadable row") from exc
            ts = ts if ts.tzinfo else ts.replace(tzinfo=NY)
            if not all(math.isfinite(x) and x > 0 for x in (o, h, l, c)):
                raise DeskError(f"{path}:{n}: missing or non-positive price")
            if h < max(o, c, l) or l > min(o, c, h):
                raise DeskError(f"{path}:{n}: high/low do not contain open/close")
            if rows and ts <= rows[-1].ts:
                raise DeskError(f"{path}:{n}: rows must be in ascending time order without duplicates")
            rows.append(Bar(ts, o, h, l, c))
    if len(rows) < 2:
        raise DeskError(f"{path}: not enough rows")
    intraday = any(b.ts - a.ts < timedelta(hours=12) for a, b in zip(rows, rows[1:]))
    if intraday:
        rows = [replace(b, ts=b.ts.astimezone(NY)) for b in rows]
    else:
        # A daily stamp names a session, not an instant. Feeds write it as
        # midnight-ish UTC; converting that to New York lands on the day before.
        rows = [replace(b, ts=datetime.combine(b.ts.date(), time(), NY)) for b in rows]
    return Bars(rows, close_only, intraday)
