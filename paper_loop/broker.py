"""The broker interface, and the simulated broker: the only one that exists.

There is no network code, no credential and no live flag in this package. The
loop refuses any broker whose exact type is not in ALLOWED_BROKERS, so adding a
real one takes a reviewed code change, not a setting.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from trading_desk.common import Bar, DeskError, commission, slip_fraction


@dataclass(frozen=True)
class EntryOrder:
    """An entry with its stop and target attached, so a fill is never unprotected."""
    id: str                 # the plan id
    symbol: str
    direction: str
    shares: float
    trigger: str            # "at_or_above" | "at_or_below"
    price: float
    limit: float            # worst price allowed; beyond it the entry is cancelled
    stop: float
    target: float
    enter_by: datetime

    @property
    def sign(self) -> int:
        return 1 if self.direction == "long" else -1

    @property
    def is_breakout(self) -> bool:
        """Buying strength or selling weakness; otherwise a resting limit order."""
        return self.trigger == ("at_or_above" if self.sign > 0 else "at_or_below")


@dataclass(frozen=True)
class Position:
    order_id: str
    symbol: str
    direction: str
    shares: float
    price: float
    stop: float
    target: float

    @property
    def sign(self) -> int:
        return 1 if self.direction == "long" else -1


@dataclass(frozen=True)
class Event:
    kind: str               # "entry" | "exit" | "cancelled"
    order_id: str
    symbol: str
    ts: datetime
    shares: float = 0.0
    price: float = 0.0
    fee: float = 0.0
    reason: str = ""


class Broker(ABC):
    @abstractmethod
    def submit(self, order: EntryOrder) -> None:
        """Accept a bracket order, or raise DeskError."""

    @abstractmethod
    def cancel(self, order_id: str) -> None: ...

    @abstractmethod
    def move_stop(self, order_id: str, stop: float) -> None:
        """Tighten a stop. Loosening one is refused."""

    @abstractmethod
    def close(self, order_id: str, reason: str) -> None:
        """Close a position at the market."""

    @abstractmethod
    def working(self) -> dict[str, EntryOrder]: ...

    @abstractmethod
    def positions(self) -> dict[str, Position]: ...

    @abstractmethod
    def advance(self, symbol: str, bar: Bar) -> list[Event]:
        """Report what happened up to the end of this bar."""


class SimBroker(Broker):
    """Fills against price bars, pessimistically.

    * Orders placed on a bar's close can first fill on the next bar.
    * If a bar touches both stop and target, the stop came first.
    * A target never fills on the bar the trade was entered.
    * Breakout entries, stops and market exits pay spread and slippage. Gaps fill at the open.
    * A resting limit entry needs a trade through its price, not just a touch.
    * Cash account: no borrowing.
    """

    def __init__(self, cash: float, rules: dict, bar_length: timedelta, max_fill: float = math.inf):
        self.cash = cash                    # equity with every position at cost, fees paid
        self._rules, self._length = rules, bar_length
        self.max_fill = max_fill            # test knob: partial fills
        self._working: dict[str, EntryOrder] = {}
        self._positions: dict[str, Position] = {}
        self._closing: dict[str, str] = {}

    def submit(self, order: EntryOrder) -> None:
        if order.id in self._working or order.id in self._positions:
            raise DeskError(f"duplicate order {order.id}")
        tied_up = sum(p.price * p.shares for p in self._positions.values()) \
            + sum(self._cost(o) for o in self._working.values())
        if not order.shares > 0 or self._cost(order) > self.cash - tied_up:
            raise DeskError(f"order {order.id} rejected: not enough simulated cash")
        self._working[order.id] = order

    def _cost(self, o: EntryOrder) -> float:
        return max(o.price, o.limit) * o.shares + 2 * commission(self._rules, o.shares)

    def cancel(self, order_id: str) -> None:
        if self._working.pop(order_id, None) is None:
            raise DeskError(f"no working order {order_id}")

    def move_stop(self, order_id: str, stop: float) -> None:
        p = self._positions[order_id]
        if (stop - p.stop) * p.sign < 0:
            raise DeskError("a stop may only be tightened")
        self._positions[order_id] = replace(p, stop=stop)

    def close(self, order_id: str, reason: str) -> None:
        if order_id not in self._positions:
            raise DeskError(f"no position {order_id}")
        self._closing.setdefault(order_id, reason)

    def working(self) -> dict[str, EntryOrder]:
        return dict(self._working)

    def positions(self) -> dict[str, Position]:
        return dict(self._positions)

    # ------------------------------------------------------------ matching
    def advance(self, symbol: str, bar: Bar) -> list[Event]:
        end, out = bar.ts + self._length, []
        for p in [p for p in self._positions.values() if p.symbol == symbol]:
            worst, best = (bar.low, bar.high) if p.sign > 0 else (bar.high, bar.low)
            if p.order_id in self._closing:
                out.append(self._exit(p, bar.open, self._closing[p.order_id], bar.ts))
            elif (bar.open - p.stop) * p.sign <= 0:
                out.append(self._exit(p, bar.open, "stop", bar.ts))
            elif (worst - p.stop) * p.sign <= 0:
                out.append(self._exit(p, p.stop, "stop", end))
            elif (best - p.target) * p.sign >= 0:
                out.append(self._exit(p, p.target, "target", end))
        for o in [o for o in self._working.values() if o.symbol == symbol]:
            if end <= o.enter_by:
                out += self._try_entry(o, bar, end)
        return out

    def _try_entry(self, o: EntryOrder, bar: Bar, end: datetime) -> list[Event]:
        high, low = (bar.high, bar.low) if o.sign > 0 else (bar.low, bar.high)
        if o.is_breakout:
            if (high - o.price) * o.sign < 0:
                return []
            at_open = (bar.open - o.price) * o.sign >= 0
            fill = (bar.open if at_open else o.price) * (1 + o.sign * slip_fraction(self._rules))
        else:
            if (low - o.price) * o.sign >= 0:
                return []
            at_open = (bar.open - o.price) * o.sign <= 0
            fill = bar.open if at_open else o.price
        ts = bar.ts if at_open else end
        del self._working[o.id]
        if (fill - o.limit) * o.sign > 1e-9:
            return [Event("cancelled", o.id, o.symbol, ts, reason=f"would fill at {fill:.4f}, past the limit {o.limit:.4f}")]
        shares = min(o.shares, self.max_fill)       # the rest of a partial fill is cancelled
        fee = commission(self._rules, shares)
        self.cash -= fee
        p = Position(o.id, o.symbol, o.direction, shares, fill, o.stop, o.target)
        self._positions[o.id] = p
        out = [Event("entry", o.id, o.symbol, ts, shares, fill, fee)]
        if (fill - o.stop) * o.sign <= 0:           # gapped straight through the stop
            out.append(self._exit(p, fill, "stop", ts))
        elif (low - o.stop) * o.sign <= 0:
            out.append(self._exit(p, o.stop, "stop", end))
        return out

    def _exit(self, p: Position, raw: float, reason: str, ts: datetime) -> Event:
        price = raw if reason == "target" else raw * (1 - p.sign * slip_fraction(self._rules))
        fee = commission(self._rules, p.shares)
        self.cash += (price - p.price) * p.shares * p.sign - fee
        del self._positions[p.order_id]
        self._closing.pop(p.order_id, None)
        return Event("exit", p.order_id, p.symbol, ts, p.shares, price, fee, reason)

    def finish(self, last: dict[str, tuple[float, datetime]]) -> list[Event]:
        """The data ran out: close what is left at the last price seen."""
        self._working.clear()
        return [self._exit(p, last[p.symbol][0], self._closing.get(p.order_id, "data_end"), last[p.symbol][1])
                for p in list(self._positions.values())]


ALLOWED_BROKERS = (SimBroker,)


def require_simulated(broker: Broker) -> Broker:
    if type(broker) not in ALLOWED_BROKERS:      # exact type: a subclass could do anything
        raise DeskError(f"{type(broker).__name__} is not allowed: this version trades simulated money only")
    return broker
