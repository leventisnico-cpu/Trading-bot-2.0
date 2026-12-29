"""The loop: one completed bar in, at most one decision per symbol out.

Order of work for each bar: stop if killed, record fills, reconcile with the
broker, check the loss limits, manage open trades, re-check waiting entries,
and only then listen to the strategy.
"""
from __future__ import annotations

import math
from collections import deque
from collections.abc import Iterable
from datetime import datetime, timedelta

from trading_desk import book, planner
from trading_desk.common import NY, Bar, Desk, DeskError, commission, number, parse_ts

from .broker import Broker, EntryOrder, Event, Position, require_simulated
from .config import OPEN, Config
from .killswitch import KillSwitch
from .strategy import Signal, Strategy

HISTORY = 3000      # bars per symbol a strategy can look back on


class PaperLoop:
    def __init__(self, desk: Desk, cfg: Config, strategy: Strategy, broker: Broker):
        self.desk, self.cfg, self.strategy = desk, cfg, strategy
        self.broker = require_simulated(broker)
        self.kill = KillSwitch(desk)
        self.rules = desk.rules()           # read once: limits cannot change mid-run
        self._bars: dict[str, deque[Bar]] = {}
        self._trade_ids: dict[str, str] = {}
        self._plans: dict[str, dict] = {}
        self._breaker_day = None            # daily loss limit hit on this date
        self._gap_day: dict[str, object] = {}
        self._clock: datetime | None = None
        events = desk.read("events")
        for e in events:
            if e["event"] == "day_halt":
                self._breaker_day = parse_ts(e["ts"]).date()
        if self.kill.reason():
            raise DeskError(f"kill switch is on ({self.kill.reason()}); reset it first")
        stuck = [t["id"] for t in book.trades(desk).values() if not t["closed"]]
        if stuck:
            raise DeskError(f"the journal has open trades the simulator knows nothing about: {', '.join(stuck)}")
        # Kill and reset may be stamped by the wall clock, so they do not date the bars.
        self._resume_after = max((parse_ts(e["ts"]) for e in events if not e["event"].startswith("kill")),
                                 default=None)

    def log(self, event: str, now: datetime, **data) -> None:
        self.desk.append("events", {"ts": now.isoformat(), "event": event, **data})

    # ------------------------------------------------------------ one bar
    def step(self, symbol: str, bar: Bar) -> None:
        now = bar.ts + self.cfg.bar_length
        if self._resume_after and now <= self._resume_after:
            raise DeskError("these bars are older than what this desk has already traded; use a new --home")
        try:
            self._step(symbol, bar, now)
        except Exception as exc:            # anything unexpected: stop, then get flat
            self._halt_all(f"{type(exc).__name__}: {exc}", now)

    def _step(self, symbol: str, bar: Bar, now: datetime) -> None:
        if self.kill.reason():
            self._get_flat()
        history = self._bars.setdefault(symbol, deque(maxlen=HISTORY))
        if (history and bar.ts <= history[-1].ts) or (self._clock and now < self._clock):
            raise DeskError(f"{symbol} bar at {bar.ts.isoformat()} is out of order")
        gap = self._bars_missing(history[-1] if history else None, bar)
        self._clock = now
        history.append(bar)
        if not self.cfg.tradable(bar.ts):
            if not self.kill.reason():
                self.strategy.on_bar(symbol, tuple(history))
            return

        for event in self.broker.advance(symbol, bar):
            self._record(event)
        self._reconcile()
        if gap:
            self._gap_day[symbol] = bar.ts.date()
            self.log("data_gap", now, symbol=symbol, why="bars are missing; no new trades here today")
        if self.kill.reason():
            self._get_flat()
            return
        self._loss_limits(now)
        if self.kill.reason():
            return
        self._manage(symbol, bar, now)
        self._recheck_waiting(now)
        signal = self.strategy.on_bar(symbol, tuple(history))
        if signal is not None:
            self._consider(signal, symbol, bar, now)

    def _bars_missing(self, before: Bar | None, bar: Bar) -> bool:
        """Regular hours must start at the open and have no holes."""
        if not self.cfg.tradable(bar.ts):
            return False
        if before and before.ts.date() == bar.ts.date() and self.cfg.tradable(before.ts):
            return bar.ts - before.ts > self.cfg.bar_length
        return bar.ts.time() > OPEN

    # ------------------------------------------------------------ journal
    def _record(self, e: Event) -> None:
        self.log(e.kind, e.ts, plan=e.order_id, symbol=e.symbol, shares=e.shares, price=round(e.price, 4),
                 fee=e.fee, reason=e.reason)
        if e.kind == "entry":
            t = book.open_trade(self.desk, now=e.ts, price=e.price, shares=e.shares, plan_id=e.order_id)
            self._trade_ids[e.order_id] = t["id"]
        elif e.kind == "exit":
            if e.order_id not in self._trade_ids:
                self.log("exit_without_journal_entry", e.ts, plan=e.order_id)
                return
            book.close_trade(self.desk, self._trade_ids[e.order_id], now=e.ts, price=e.price, reason=e.reason,
                             fees=e.fee + commission(self.rules, e.shares),
                             ideas=f"Automated paper trade, strategy {self.strategy.name}.")

    def _reconcile(self) -> None:
        ours = {t["plan_id"]: (t["symbol"], t["direction"], t["shares"])
                for t in book.trades(self.desk).values() if not t["closed"]}
        theirs = {p.order_id: (p.symbol, p.direction, p.shares) for p in self.broker.positions().values()}
        if ours != theirs:
            raise DeskError(f"journal and broker disagree: {ours} vs {theirs}")

    # ------------------------------------------------------------ safety
    def _get_flat(self) -> None:
        for order_id in self.broker.working():
            self.broker.cancel(order_id)
        for order_id in self.broker.positions():
            self.broker.close(order_id, "halt")

    def _halt_all(self, reason: str, now: datetime) -> None:
        try:
            self.kill.trip(reason, now)
        finally:
            self._get_flat()

    def _open_pnl(self, p: Position) -> float:
        """What the position would add to equity if closed now, both fees included."""
        mark = self._bars[p.symbol][-1].close
        return (mark - p.price) * p.shares * p.sign - 2 * commission(self.rules, p.shares)

    def _loss_limits(self, now: datetime) -> None:
        """Unlike the planner's own limits, these count open losses too."""
        acct, risk = book.account(self.desk, self.rules, now), self.rules["risk"]
        floating = sum(self._open_pnl(p) for p in self.broker.positions().values())
        peak = acct["equity"] / (1 - acct["drawdown_pct"] / 100)
        drawdown = 100 * (peak - acct["equity"] - floating) / peak
        if drawdown >= risk["max_drawdown_pct"]:
            self._halt_all(f"drawdown {drawdown:.1f}% reached the {risk['max_drawdown_pct']:g}% limit", now)
            return
        day, limit = acct["pnl_today"] + floating, acct["day_start_equity"] * risk["daily_loss_limit_pct"] / 100
        if day <= -limit and self._breaker_day != now.date():
            self._breaker_day = now.date()
            self.log("day_halt", now, pnl_today=round(day, 2), limit=round(-limit, 2))
            self._get_flat()

    # ------------------------------------------------------------ open trades
    def _manage(self, symbol: str, bar: Bar, now: datetime) -> None:
        for order_id, p in self.broker.positions().items():
            plan = self._plans[order_id]
            if now >= min(parse_ts(plan["exit_by"]), self.cfg.flat_at(now.date())):
                self.broker.close(order_id, "time")
            elif p.symbol == symbol and self.cfg.breakeven_at_r and (p.price - p.stop) * p.sign > 0:
                best = bar.high if p.sign > 0 else bar.low
                risk = abs(p.price - plan["stop"])
                if (best - p.price) * p.sign >= self.cfg.breakeven_at_r * risk:
                    self.broker.move_stop(order_id, p.price)
                    self.log("stop_moved", now, plan=order_id, stop=round(p.price, 4), why="breakeven")

    # ------------------------------------------------------------ entries
    def _account(self, now: datetime, *, ignoring: str = "") -> dict:
        """The journal's account, with waiting entries counted as if filled, so
        two of them cannot slip past a limit together."""
        acct = book.account(self.desk, self.rules, now)
        waiting = [o for o in self.broker.working().values() if o.id != ignoring]
        return dict(acct, open=acct["open"] + [{"price": o.limit, "shares": o.shares} for o in waiting],
                    open_risk=acct["open_risk"] + sum(abs(o.limit - o.stop) * o.shares for o in waiting),
                    trades_today=acct["trades_today"] + len(waiting))

    def _recheck_waiting(self, now: datetime) -> None:
        """Cancel an entry if the checks would refuse it by the end of the next bar."""
        calendar, then = planner.load_calendar(self.desk), now + self.cfg.bar_length
        for order_id in self.broker.working():
            result = planner.evaluate(self._plans[order_id], self.rules, self._account(now, ignoring=order_id),
                                      calendar, then)
            why = [f"{c['check']}: {c['detail']}" for c in result["checks"] if not c["ok"]]
            if now >= self.cfg.flat_at(now.date()):
                why.append("end of day")
            if why:
                self.broker.cancel(order_id)
                self.log("cancelled", now, plan=order_id, reason="; ".join(why))

    def _intake(self, s: Signal, symbol: str, bar: Bar, now: datetime) -> str:
        """Why a signal is not even worth planning, or an empty string."""
        if not isinstance(s, Signal):
            raise DeskError(f"strategy returned {type(s).__name__}, not a Signal")
        for value, name in ((s.entry, "entry"), (s.stop, "stop"), (s.target, "target")):
            number(value, name)
        if s.symbol != symbol:
            raise DeskError(f"strategy was shown {symbol} but signalled {s.symbol}")
        if s.enter_by.tzinfo is None or s.exit_by.tzinfo is None:
            raise DeskError("signal times need a time zone")
        if self._breaker_day == now.date():
            return "daily loss limit was hit; done for the day"
        if self._gap_day.get(symbol) == now.date():
            return "bars are missing today"
        if not self.cfg.entry_start <= now.time() <= self.cfg.entry_end:
            return "outside the entry window"
        if s.exit_by.astimezone(NY) > self.cfg.flat_at(now.date()):
            return "would be held past the end-of-day exit"
        busy = [*self.broker.working().values(), *self.broker.positions().values()]
        if any(x.symbol == symbol for x in busy):
            return f"already in, or waiting on, a {symbol} trade"
        sign = 1 if s.direction == "long" else -1
        if (bar.close - s.stop) * sign <= 0:
            return "price is already through the stop"
        return ""

    def _consider(self, s: Signal, symbol: str, bar: Bar, now: datetime) -> None:
        refuse = self._intake(s, symbol, bar, now)
        self.log("signal", now, strategy=self.strategy.name, symbol=s.symbol, direction=s.direction,
                 entry=s.entry, trigger=s.trigger, stop=s.stop, target=s.target)
        if refuse:
            self.log("refused", now, symbol=symbol, reason=refuse)
            return
        sign = 1 if s.direction == "long" else -1
        breakout = s.trigger == ("at_or_above" if sign > 0 else "at_or_below")
        limit = s.entry * (1 + sign * self.cfg.max_chase_bps / 1e4) if breakout else s.entry
        acct = self._account(now)
        plan = {
            "symbol": s.symbol, "direction": s.direction, "entry": {"price": s.entry, "trigger": s.trigger},
            "stop": s.stop, "target": s.target, "enter_by": s.enter_by.isoformat(), "exit_by": s.exit_by.isoformat(),
            "thesis": s.thesis, "invalidation": s.invalidation, "setup": {"name": self.strategy.name},
            "shares": self._size(acct, limit, s.stop)}
        # Judge the worst fill the order allows, not just the price hoped for.
        worst = planner.evaluate(dict(plan, entry=dict(plan["entry"], price=limit)), self.rules, acct,
                                 planner.load_calendar(self.desk), now)
        saved = planner.save_plan(self.desk, plan, now, acct, self.strategy.evidence)
        failed = [f"{c['check']}: {c['detail']}" for c in saved["checks"] if not c["ok"]] or \
            [f"{c['check']} at the worst allowed fill {limit:.2f}: {c['detail']}" for c in worst["checks"] if not c["ok"]]
        if failed:
            self.log("refused", now, plan=saved["id"], symbol=symbol, reason="; ".join(failed))
            return
        if self.kill.reason():
            return
        order = EntryOrder(saved["id"], s.symbol, s.direction, plan["shares"], s.trigger, s.entry, limit,
                           s.stop, s.target, s.enter_by)
        self.broker.submit(order)
        self._plans[order.id] = plan
        self.log("order", now, plan=order.id, symbol=symbol, shares=order.shares, price=order.price,
                 limit=round(limit, 4), stop=order.stop, target=order.target)

    def _size(self, acct: dict, limit: float, stop: float) -> float:
        """The planner's size, trimmed to the position value still unused."""
        shares, step = planner.max_shares(self.rules, acct["equity"], limit, stop, acct["open_risk"]), \
            self.rules["account"]["share_step"]
        free = acct["equity"] * self.rules["risk"]["max_position_pct"] / 100 \
            - sum(t["price"] * t["shares"] for t in acct["open"]) - 2 * commission(self.rules, shares)
        return min(shares, max(0.0, math.floor(free / limit / step + 1e-9) * step))

    # ------------------------------------------------------------ a whole run
    def run(self, feed: Iterable[tuple[str, Bar]]) -> dict:
        for symbol, bar in feed:
            self.step(symbol, bar)
        last = {s: (b[-1].close, b[-1].ts + self.cfg.bar_length) for s, b in self._bars.items() if b}
        for event in self.broker.finish(last):
            self._record(event)
        return book.analytics(self.desk) | {"kill_switch": self.kill.reason() or "off"}


def merge(series: dict[str, list[Bar]], bar_length: timedelta) -> list[tuple[str, Bar]]:
    """Interleave several symbols in time order, after checking the bar size."""
    for symbol, rows in series.items():
        shortest = min(b.ts - a.ts for a, b in zip(rows, rows[1:]))
        if shortest != bar_length:
            raise DeskError(f"{symbol} bars are {shortest} apart, but bar_minutes says {bar_length}")
    return sorted(((s, b) for s, rows in series.items() for b in rows), key=lambda x: (x[1].ts, x[0]))
