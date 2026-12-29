"""What a strategy may say, and the placeholder that stands in for the TJR rules.

A strategy is a pure reader of completed bars. It never sizes, never sees the
account and never talks to a broker; the loop does all of that.
"""
from __future__ import annotations

import importlib
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from trading_desk.common import NY, Bar, DeskError


@dataclass(frozen=True)
class Signal:
    symbol: str
    direction: str          # "long" | "short"
    entry: float
    trigger: str            # "at_or_above" | "at_or_below"
    stop: float
    target: float
    enter_by: datetime
    exit_by: datetime
    thesis: str             # why price should move (40+ characters)
    invalidation: str       # what would prove it wrong before the stop


class Strategy(ABC):
    name: str = ""          # written on every plan and trade
    evidence: str = "UNTESTED"   # where the backtest is and what it concluded

    @abstractmethod
    def on_bar(self, symbol: str, bars: Sequence[Bar]) -> Signal | None:
        """Called as each bar closes. `bars` holds completed bars only, oldest
        first, ending with the one that just closed. `Bar.ts` is the bar's OPEN
        time in New York. Extended-hours bars are included when the data has
        them; signals given on those are ignored."""


class PlaceholderSweep(Strategy):
    """NOT TJR's rules and not a tested idea. It exists to exercise the loop.

    Price dips under the low of the last 12 bars of the day, then closes back
    above it: buy, stop under the dip, target three times the risk.
    """
    name = "PLACEHOLDER-not-TJR"
    evidence = "UNTESTED placeholder: exercises the loop, says nothing about TJR's rules or profit"
    lookback, target_r, stop_pad = 12, 3.0, 0.0002
    bar_length = timedelta(minutes=5)

    def on_bar(self, symbol: str, bars: Sequence[Bar]) -> Signal | None:
        last = bars[-1]
        prior = [b for b in bars[-self.lookback - 1:-1] if b.ts.date() == last.ts.date()]
        if len(prior) < self.lookback:
            return None
        low = min(b.low for b in prior)
        if not last.low < low < last.close:
            return None
        entry, stop = round(last.close, 2), round(last.low * (1 - self.stop_pad), 2)
        return Signal(
            symbol=symbol, direction="long", entry=entry, trigger="at_or_above", stop=stop,
            target=round(entry + self.target_r * (entry - stop), 2),
            enter_by=last.ts + self.bar_length * 4,
            exit_by=datetime.combine(last.ts.date(), time(12, 45), NY),
            thesis=f"PLACEHOLDER, not TJR: price swept the recent low {low:.2f} and closed back above it.",
            invalidation=f"A close back under {low:.2f}.")


BUILT_IN = {"placeholder": PlaceholderSweep}


def load_strategy(spec: str) -> Strategy:
    cls = BUILT_IN.get(spec)
    if cls is None:
        module, _, attr = spec.partition(":")
        try:
            cls = getattr(importlib.import_module(module), attr)
        except (ImportError, AttributeError, ValueError) as exc:
            raise DeskError(f"no strategy {spec!r}; use {', '.join(BUILT_IN)} or package.module:ClassName") from exc
    if not (isinstance(cls, type) and issubclass(cls, Strategy)) or not cls.name:
        raise DeskError(f"{spec} must be a Strategy subclass with a name")
    return cls()
