"""Practice accounts that trade the skill's setups by themselves. No broker, no real money.

python3 -m day_trader.book STATE_DIR --cache CACHE [--start YYYY-MM-DD]

Run it after the close. It works through every finished session it has not seen yet, takes
each decision with only the bars that existed at that minute, and appends to
STATE_DIR/<account>/trades.csv and days.csv.
"""

import argparse
import csv
import datetime
from pathlib import Path

from . import data, signals
from .skill import entry as E, risk as R, size as S

START_EQUITY = 100_000.0
RISK_PCT = 0.5            # of equity, per trade
DAILY_LOSS_PCT = 1.5
MAX_TRADES = 3
MAX_POSITION_PCT = 25
MAX_COST_SHARE = 0.20     # refuse a trade whose costs eat more than this share of its risk
MAX_PER_SECTOR = 1
HALF_RISK_AT = 0.05       # fall from the peak at which risk is halved
STOP_AT = 0.08            # fall at which the account stops for good
MIN_COVERAGE = 0.90       # share of the stock list that must have prices
ACCOUNTS = {"skill": "S1", "busy": "S2"}

TRADE_FIELDS = ["day", "symbol", "sector", "qty", "time_in", "entry", "stop", "target",
                "time_out", "exit", "why", "rvol", "costs", "pnl", "net_r"]
DAY_FIELDS = ["day", "equity", "pnl", "trades", "signals", "refused", "fall_from_peak", "note"]


def config(equity, risk_pct):
    """The skill's own config keys, scaled to the account."""
    return {
        "budget": equity, "cash_buffer_pct": 10, "max_position_pct": MAX_POSITION_PCT,
        "max_order_usd": equity * MAX_POSITION_PCT / 100, "min_order_usd": 500,
        "max_loss_per_trade_usd": round(equity * risk_pct / 100, 2),
        "max_daily_loss_usd": round(equity * DAILY_LOSS_PCT / 100, 2),
        "max_trades_per_day": MAX_TRADES, "max_orders_per_day": 2 * MAX_TRADES,
        "min_reward_risk": 0.95, "require_stop": True, "paper": True,
        "no_entries_before": "09:45", "no_entries_after": "15:30", "flat_by": "15:55",
        "allow_short": False, "allow_margin": False, "allow_options": False,
    }


def clock(slot, end=False):
    m = 570 + 5 * (slot + end)
    return "%02d:%02d" % (m // 60, m % 60)


def utc(day, slot):
    return E.eastern_to_utc(datetime.datetime.fromisoformat("%sT%s:00" % (day, clock(slot, True))))


def run_day(book, sectors, day, test, equity, risk_pct):
    """One session. Returns (rows, number of signals, refusals {reason: count})."""
    cfg = config(equity, risk_pct)
    found = signals.day_trades(book, day, test)
    traded = {t.symbol: sum(b["v"] * b["c"] for k, b in book[t.symbol][day].items() if k <= t.slot_in)
              for t in found}
    found.sort(key=lambda t: (t.slot_in, -traded[t.symbol]))
    rows, refused, placed, held = [], {}, [], []

    def refuse(why):
        refused[why] = refused.get(why, 0) + 1

    for t in found:
        if len(rows) >= MAX_TRADES:
            refuse("trades")
            continue
        round_trip = 2 * (signals.SLIP * t.entry + signals.COMMISSION)
        if round_trip > MAX_COST_SHARE * t.risk:
            refuse("costs")
            continue
        if sum(r["sector"] == sectors[t.symbol] for r in rows) >= MAX_PER_SECTOR:
            refuse("sector")
            continue
        # Money still tied up in trades that are open at this minute.
        open_now = [h for h in held if h["t"].slot_out > t.slot_in]
        cash = equity - sum(h["qty"] * h["t"].entry for h in open_now)
        positions = [{"ticker": h["t"].symbol, "lots": [
            {"shares": h["qty"], "cost": h["qty"] * h["t"].entry}]} for h in open_now]
        plan = {"symbol": t.symbol, "side": "buy", "date": day, "entry": t.entry, "stop": t.stop,
                "target": t.target, "setup": "orb", "entry_time": clock(t.slot_in, True)}
        order = S.bracket_order(S.size_trade(plan, cfg, cash=cash))
        if not order:
            refuse("size")
            continue
        verdict = R.check([order], cfg, portfolio={"cash": cash, "positions": positions},
                          state={"orders": placed}, now=utc(day, t.slot_in))["results"][0]
        if verdict["verdict"] != "PASS":
            refuse(verdict["reasons"][0].split(":")[0])
            continue
        qty = int(order["qty"])
        placed.append({"date": day, "status": "placed", "kind": "entry", "side": "buy",
                       "symbol": t.symbol, "max_loss": verdict["max_loss"]})
        held.append({"t": t, "qty": qty})
        rows.append({
            "day": day, "symbol": t.symbol, "sector": sectors[t.symbol], "qty": qty,
            "time_in": clock(t.slot_in, True), "entry": round(t.entry, 2), "stop": t.stop, "target": t.target,
            "time_out": clock(t.slot_out), "exit": round(t.exit, 4), "why": t.why, "rvol": round(t.rvol, 2),
            "costs": round(qty * t.cost, 2), "pnl": round(qty * (t.exit - t.entry - t.cost), 2),
            "net_r": round(t.net_r, 3)})
    return rows, len(found), refused


def read(path):
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def append(path, fields, rows):
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fields)
        if new:
            w.writeheader()
        w.writerows(rows)


def finished(day, now_utc):
    """True half an hour after the close, when Yahoo's last bars have settled."""
    return now_utc >= E.eastern_to_utc(datetime.datetime.fromisoformat(day + "T16:30:00"))


def update(account, test, folder, book, sectors, days):
    folder = Path(folder) / account
    folder.mkdir(parents=True, exist_ok=True)
    past = read(folder / "days.csv")
    equity = float(past[-1]["equity"]) if past else START_EQUITY
    peak = max([START_EQUITY] + [float(r["equity"]) for r in past])
    seen = past[-1]["day"] if past else ""
    for day in (d for d in days if d > seen):
        fall = 1 - equity / peak
        covered = sum(day in s and 0 in s[day] for s in book.values()) / len(sectors)
        rows, n, refused, note = [], 0, {}, ""
        if fall >= STOP_AT:
            note = "stopped: down %.1f%%" % (100 * fall)
        elif covered < MIN_COVERAGE:
            note = "no trades: prices for only %.0f%% of stocks" % (100 * covered)
        else:
            pct = RISK_PCT / 2 if fall >= HALF_RISK_AT else RISK_PCT
            rows, n, refused = run_day(book, sectors, day, test, equity, pct)
            note = "half risk" if pct < RISK_PCT else ""
        pnl = sum(r["pnl"] for r in rows)
        equity = round(equity + pnl, 2)
        peak = max(peak, equity)
        # Trades first: if the run dies between the two, the check in main() reports it.
        append(folder / "trades.csv", TRADE_FIELDS, rows)
        append(folder / "days.csv", DAY_FIELDS, [{
            "day": day, "equity": equity, "pnl": round(pnl, 2), "trades": len(rows), "signals": n,
            "refused": " ".join("%s=%d" % kv for kv in sorted(refused.items())),
            "fall_from_peak": round(1 - equity / peak, 4), "note": note}])


def problems(folder):
    """The two files must agree, or the account is not to be trusted."""
    days, trades = read(folder / "days.csv"), read(folder / "trades.csv")
    out = []
    if len({r["day"] for r in days}) != len(days):
        out.append("a day is recorded twice")
    if days:
        total = START_EQUITY + sum(float(t["pnl"]) for t in trades)
        if abs(total - float(days[-1]["equity"])) > 0.05 * max(1, len(days)):
            out.append("trades add up to %.2f but equity says %s" % (total, days[-1]["equity"]))
    return out


def report(folder):
    days, trades = read(folder / "days.csv"), read(folder / "trades.csv")
    if not days:
        return "no finished session yet"
    r = [float(t["net_r"]) for t in trades]
    return "%s: $%s (%+.2f%%), %d sessions, %d trades, %d won, average %+.2fR, costs $%.0f, worst fall %.1f%%%s" % (
        days[-1]["day"], format(float(days[-1]["equity"]), ",.2f"),
        100 * (float(days[-1]["equity"]) / START_EQUITY - 1), len(days), len(trades), sum(x > 0 for x in r),
        sum(r) / len(r) if r else 0, sum(float(t["costs"]) for t in trades),
        100 * max(float(d["fall_from_peak"]) for d in days),
        "; " + days[-1]["note"] if days[-1]["note"] else "")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("state")
    p.add_argument("--cache", required=True, help="an empty or same-day folder for downloaded prices")
    p.add_argument("--start", default="2026-12-29", help="first session to trade")
    a = p.parse_args(argv)
    broken = {n: problems(Path(a.state) / n) for n in ACCOUNTS}
    if any(broken.values()):
        print("STOPPED, the records disagree:", broken)
        return 1
    sectors = data.universe()
    failed = data.fetch(sectors, a.cache)
    if failed:
        print("no prices for %d stocks: %s" % (len(failed), " ".join(failed[:10])))
    book = data.load(sectors, a.cache)
    now = E.utc_now()
    days = sorted({d for s in book.values() for d in s if d >= a.start and data.full_day(d) and finished(d, now)})
    for account, test in ACCOUNTS.items():
        update(account, test, a.state, book, sectors, days)
        print("%-6s %s" % (account, report(Path(a.state) / account)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
