"""Loop settings. Unknown or missing keys are errors, so a typo cannot disable a setting."""
from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from trading_desk.common import NY, DeskError

DEFAULT = Path(__file__).with_name("config.toml")
OPEN, CLOSE, EARLY_FLAT = time(9, 30), time(16), time(12, 55)


@dataclass(frozen=True)
class Config:
    strategy: str
    bar_minutes: int
    entry_start: time
    entry_end: time
    flat_by: time
    early_closes: frozenset[date]
    max_chase_bps: float
    breakeven_at_r: float

    @property
    def bar_length(self) -> timedelta:
        return timedelta(minutes=self.bar_minutes)

    def flat_at(self, day: date) -> datetime:
        return datetime.combine(day, EARLY_FLAT if day in self.early_closes else self.flat_by, NY)

    def tradable(self, bar_open: datetime) -> bool:
        """Does this bar lie inside regular exchange hours?"""
        return bar_open.weekday() < 5 and bar_open.time() >= OPEN \
            and bar_open + self.bar_length <= datetime.combine(bar_open.date(), CLOSE, NY)


def load_config(path: str | Path = DEFAULT) -> Config:
    path = Path(path)
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise DeskError(f"cannot read {path}: {exc}") from exc
    shape = {s: set(v) for s, v in tomllib.loads(DEFAULT.read_text(encoding="utf-8")).items()}
    if {s: set(v) if isinstance(v, dict) else v for s, v in raw.items()} != shape:
        raise DeskError(f"{path}: sections and keys must be exactly those in {DEFAULT.name}")
    if raw["loop"]["mode"] != "simulated":
        raise DeskError(f"mode {raw['loop']['mode']!r} does not exist; this version only simulates")
    try:
        cfg = Config(
            strategy=raw["loop"]["strategy"], bar_minutes=int(raw["loop"]["bar_minutes"]),
            entry_start=time.fromisoformat(raw["session"]["entry_start"]),
            entry_end=time.fromisoformat(raw["session"]["entry_end"]),
            flat_by=time.fromisoformat(raw["session"]["flat_by"]),
            early_closes=frozenset(date.fromisoformat(d) for d in raw["session"]["early_closes"]),
            max_chase_bps=float(raw["execution"]["max_chase_bps"]),
            breakeven_at_r=float(raw["manage"]["breakeven_at_r"]))
    except (TypeError, ValueError) as exc:
        raise DeskError(f"{path}: {exc}") from exc
    if not 1 <= cfg.bar_minutes <= 60:
        raise DeskError("bar_minutes must be from 1 to 60")
    if not OPEN <= cfg.entry_start < cfg.entry_end < cfg.flat_by < CLOSE:
        raise DeskError("session times must run 09:30 <= entry_start < entry_end < flat_by < 16:00")
    if not all(math.isfinite(x) and x >= 0 for x in (cfg.max_chase_bps, cfg.breakeven_at_r)):
        raise DeskError("max_chase_bps and breakeven_at_r must be 0 or more")
    return cfg
