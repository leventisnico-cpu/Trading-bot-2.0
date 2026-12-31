"""The team's practice day-trading account. No broker, no real money.

python3 team/day_live.py /mnt/project-files/team/            one check: new prices, decisions, records
python3 team/day_live.py /mnt/project-files/team/ --replay OUT.csv   past days on 5-minute prices, never counted

Prices are kept as first seen, so the account can be worked out again from its start and past trades never change.
Writes live.json, feed.jsonl, daytrades.csv, days.csv, trades.csv and board.json.
"""

import csv
import json
import sys
from pathlib import Path

import big
import breakaway
import day
import news
import numpy as np
import pandas as pd
import playbook
import store

EVERY = 60
RULES = 3                                            # goes up when anything that decides entries, exits or size changes
KEY = {"SPY": "SPY", "BTC-USD": "BTC"}
STEP = {"1m": pd.Timedelta(minutes=1), "5m": pd.Timedelta(minutes=5)}
PATIENCE = pd.Timedelta(minutes=2)
STRATEGY = {
    "name": "Half-hourly breakaway (published by Zarattini, Aziz and Barbon)", "timeframe": "5m, looked at every half hour",
    "idea": "When the S&P 500 leaves the range it usually keeps at that time of day, the move often runs on until the close.",
    "entry": "At 10:00, 10:30 ... 3:30 PM: long above the band and the day's average price, short below both",
    "exit": "At the first half hour where that is no longer true, or at 3:55 PM (12:55 PM on short days). Never overnight. No trades on quiet days",
    "risk": "0.25% of the account on a normal day's move, at most 50% in SPY; emergency stop at 3 normal days; done for the day after a 1% loss; all stops at 6%",
    "tested": "FAILED its final check on unseen prices, 2024 to Sept 2026: 553 trades, -4.7% a year at full size, about -0.6% at ours. 2005-2023 had shown a small gain. Paper only.",
}
MARKETS = ("SPY",)


def finished(m, raw, size, now):
    q = raw["indicators"]["quote"][0]
    b = pd.DataFrame(q, pd.to_datetime(raw["timestamp"], unit="s", utc=True))[store.COLUMNS].dropna()
    b = b[~b.index.duplicated()].sort_index()
    b = b[b.index == b.index.floor(size)]
    if m == "SPY":
        minute = day.clock(m, b.index)[1]
        b = b[(minute >= 570) & (minute < 960)]
    return b[b.index + size + PATIENCE <= now]


def refresh(folder, now):
    """Adds finished bars that are later than the stored ones. Stops when there is a hole Yahoo can no longer fill."""
    folder.mkdir(parents=True, exist_ok=True)
    out = {"1m": {}, "5m": {}}
    for m in MARKETS:
        for size, span in (("1m", "5d"), ("5m", "60d")):
            path = folder / f"{m}-{size}.csv"
            url = store.URL.replace("1h", size)
            old = None
            if path.exists():
                old = pd.read_csv(path, index_col=0)
                old.index = pd.to_datetime(old.index, utc=True)
                span = "5d"
            raw = store.fetch(m, span, url)
            new = finished(m, raw, STEP[size], now)
            if old is not None:
                if len(new) and new.index[0] > old.index[-1] + STEP[size]:
                    raise SystemExit(f"STOPPED: prices of {m} are missing after {old.index[-1]}")
                new = new[new.index > old.index[-1]]
            if len(new):
                new.to_csv(path, mode="a", header=old is None)
            out[size][m] = (pd.concat([old, new]) if old is not None else new).astype(float)
    return out


def holds(folder):
    path, out = folder / "holds.csv", {}
    for x in csv.DictReader(path.open(newline="")) if path.exists() else []:
        start = max(news.utc(x["from_utc"]), news.utc(x["written_utc"]))
        for m in MARKETS if x["market"] == "ALL" else [x["market"]]:
            out.setdefault(m, []).append((start, news.utc(x["to_utc"])))
    return out


def iso(t):
    return pd.Timestamp(t).strftime("%Y-%m-%dT%H:%M:%SZ")


def side(x):
    return "long" if x > 0 else "short"


def views(x, v):
    """What each agent sees at one moment. `x` is the breakaway's row, `v` the watchers' row. Only analytics and big money decide."""
    pos = lambda up, down: "up" if up else "down" if down else "flat"
    n, away = (lambda a: "%.2f" % a), x["open"] / x["before"] - 1
    out = {
        "analytics": (pos(x["close"] > x["top"], x["close"] < x["bottom"]), f"Usual band now {n(x['bottom'])} to {n(x['top'])}, price {n(x['close'])}. This decides, together with big money"),
        "bigmoney": (pos(x["close"] > x["average"], x["close"] < x["average"]), f"Price {n(x['close'])} against the day's average traded price {n(x['average'])}. This must agree"),
        "research": (pos(away > 0, away < 0), f"Today opened {100 * away:+.2f}% from yesterday's close of {n(x['before'])}. Watching only"),
    }
    for a in ("scanner", "movers", "timemachine"):
        out[a] = (pos(v[a] > 0, v[a] < 0), day.words("SPY", v, a) + ". Watching only")
    return out


def feed(got, watch, start, kinds, book):
    """What the agents passed to each other at every look, in order. Every line comes from their own numbers. Orders and fills are those of `book`, the big size."""
    out = []
    add = lambda t, a, b, kind, text: out.append({"ts": iso(t), "from": a, "to": b, "market": "SPY", "kind": kind, "text": text[:199]})
    d = got["plan"]["SPY"]
    for t, x in d[d.index >= start].iterrows():
        if x["minute"] == breakaway.LOOKS[0]:
            add(t, "calendar", "team", "note", f"Day type: {kinds[x['date']]}. A normal day moves {100 * x['unit']:.2f}%, today opened {100 * (x['open'] / x['before'] - 1):+.2f}%. Playbook: {'gap and go' if x['date'] in book['gaps'] else 'stay out today' if kinds[x['date']] in playbook.STAY_OUT else 'trade the breakaway'}")
        for a, (_, text) in views(x, watch.loc[t]).items():
            add(t, a, "planner" if a in ("analytics", "bigmoney") else "team", "analysis", text)
        if x["minute"] >= big.OUT:
            if x["minute"] == big.OUT:
                add(t, "planner", "team", "signal", "11:00: everything closed, no new trades today")
            continue
        if x["date"] in book["gaps"]:
            if x["minute"] == breakaway.LOOKS[0]:
                add(t, "planner", "team", "signal", f"Gap and go: {'long' if x['open'] > x['before'] else 'short'}, out on a 5-minute close back through the open at {x['open']:.2f}")
            continue
        quiet = kinds[x["date"]] in playbook.STAY_OUT
        call = "Quiet day: the playbook says stay out" if quiet else {1: "Above both: long", -1: "Below both: short", 0: "Not beyond both the band and the average: no position"}[int(x["want"])]
        add(t, "planner", "team", "signal", call)
    for t, _, a, text in book["notes"]:
        add(t, a, "planner", "risk", text)
    for p in [*book["trades"], *book["held"].values()]:
        stop = p.get("stop0", p["stop"])
        add(p["opened"], "planner", "alerts", "order", f"{side(p['side']).capitalize()} {p['qty']:.0f} shares at {p['entry']:,.2f}, emergency stop {stop:,.2f}: {p.get('why_in') or p.get('why')}")
        if "closed" in p:
            who, why = p["why_out"].split(": ", 1)
            add(p["closed"], who, "journal", "fill", f"Closed {side(p['side'])} at {p['exit']:,.2f}: {why}. Result ${p['pnl']:+,.2f} after costs")
    order = {"analysis": 0, "signal": 1, "risk": 2, "fill": 3, "order": 4, "note": 5}
    return sorted(out, key=lambda x: (x["ts"], order[x["kind"]]))


def write_rows(path, rows):
    if rows:
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]))
            w.writeheader()
            w.writerows(rows)


def round_trips(trades, sent=()):
    return [{"opened_utc": iso(x["opened"]), "closed_utc": iso(x["closed"]), "market": KEY[x["market"]], "side": side(x["side"]), "qty": x["qty"],
             "entry": round(x["entry"], 2), "exit": round(x["exit"], 2), "pnl_usd": round(x["pnl"], 2), "why_in": x["why_in"], "why_out": x["why_out"],
             "stop": round(x["stop"], 2), "r": round(x["r"], 2), "before_costs_usd": round(x["gross"], 2),
             "risk_usd": round(x["risk"], 2), "rules": RULES,
             "on_tradingview": "yes" if (KEY[x["market"]], iso(x["opened"])) in sent else "no"} for x in trades]


def reports(folder):
    """Days with a US jobs or consumer price report, from the holds written beforehand."""
    path = folder / "holds.csv"
    rows = csv.DictReader(path.open(newline="")) if path.exists() else []
    return {str(news.utc(x["to_utc"]).tz_convert("America/New_York").date()) for x in rows if x["reason"].startswith(("US jobs", "US consumer"))}


def on_time(folder, name="day_orders.csv"):
    """The team trades that were really placed on TradingView in time, as the TradingView thread logged them."""
    path = folder / "tradingview" / name
    rows = csv.DictReader(path.open(newline="")) if path.exists() else []
    return {(x["market"], x["opened_utc"]) for x in rows if x["placed_in_time"] == "yes"}


def summary(trades):
    if len(trades) < 2:
        return {"trades": len(trades)}
    r, g = np.array([x["r"] for x in trades]), sum(x["gross"] for x in trades)
    return {"trades": len(r), "won_pct": round(100 * float((r > 0).mean())), "average_r": round(float(r.mean()), 3),
            "t": round(float(r.mean() / r.std(ddof=1) * len(r) ** 0.5), 2), "before_costs_usd": round(g), "after_costs_usd": round(sum(x["pnl"] for x in trades))}


def main(folder, now=None):
    folder, now = Path(folder), now or pd.Timestamp.now("UTC")
    begin = json.loads((folder / "day_start.json").read_text())
    start, first = pd.Timestamp(begin["from"]), begin["equity"]
    bars = refresh(folder / "daybars", now)
    got = breakaway.run(bars["5m"], bars["1m"], start, first, holds(folder), begin["peak"], reports(folder))
    watch = day.votes({"SPY": bars["5m"]["SPY"]}, day.FULL)["SPY"]
    watch = watch[1].join(watch[0]).set_axis(bars["5m"]["SPY"].index + day.BAR)
    sent = on_time(folder)
    table = breakaway.table(bars["5m"]["SPY"])
    kinds = playbook.by_day(table, reports(folder))
    kind = lambda t: kinds[day.clock("SPY", pd.DatetimeIndex([pd.Timestamp(t)]))[0][0]]
    trips = [{**x, "day_type": ""} for x in begin["earlier_round_trips"]]
    trips += [{**x, "day_type": kind(x["opened_utc"])} for x in round_trips(got["trades"], sent)]
    path = folder / "daytrades.csv"
    old = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    if [(x["opened_utc"], x["side"]) for x in old] != [(x["opened_utc"], x["side"]) for x in trips[: len(old)]]:
        print("STOPPED: recorded trades no longer match the prices")
        return
    write_rows(path, trips)
    today, rows, peak = now.normalize(), list(begin["earlier_days"]), begin["peak"]
    for d, e in got["days"].items():
        peak = max(peak, e)
        if d < today:
            rows.append({"day": str(d.date()), "equity": round(e, 2), "fall_pct": round(100 * (1 - e / peak), 2),
                         "trades": sum(x["closed_utc"][:10] == str(d.date()) for x in trips)})
    write_rows(folder / "days.csv", rows)
    (folder / "ideas").mkdir(exist_ok=True)
    write_rows(folder / "ideas" / "afternoon-short.csv", breakaway.afternoon_short(bars["5m"]["SPY"], start))
    fills = [[x["opened"], x["side"], x["qty"], x["entry"], x["why_in"]] for x in got["trades"]]
    fills += [[x["closed"], -x["side"], x["qty"], x["exit"], x["why_out"]] for x in got["trades"]]
    fills += [[p["opened"], p["side"], p["qty"], p["entry"], p["why"]] for p in got["held"].values()]
    with (folder / "trades.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_utc", "market", "side", "pct_of_account", "price", "why"])
        w.writerows(begin["earlier_trades"])
        w.writerows([str(t)[:16], "SPY", "buy" if s > 0 else "sell", round(100 * q * p / first, 2), round(p, 4), why]
                    for t, s, q, p, why in sorted(fills, key=lambda x: x[0]))
    told = big.record(folder / "big", bars, start, holds(folder), reports(folder), sent, now)
    if not told:
        return
    path = folder / "feed.jsonl"
    seen = set(path.read_text().splitlines()) if path.exists() else set()
    with path.open("a") as f:
        f.writelines(x + "\n" for x in map(json.dumps, feed(got, watch, start, kinds, told[1])) if x not in seen)

    b5 = bars["5m"]["SPY"]
    x, p, ahead = table.iloc[-1], got["held"].get("SPY"), breakaway.next_levels(b5, now)
    agents = {a: {"view": v, "says": text[:199]} for a, (v, text) in views(x, watch.iloc[-1]).items()}
    when = lambda m: "%d:%02d %s" % ((m // 60 - 1) % 12 + 1, m % 60, "AM" if m < 720 else "PM")
    if ahead and kinds.get(x["date"]) in playbook.STAY_OUT:
        plan = "A quiet day: the playbook says no trades today"
    elif ahead:
        plan = f"Next look {when(ahead[0])}: long above {ahead[1]:.2f}, short below {ahead[2]:.2f}, if the average price agrees; otherwise no position"
    else:
        plan = "Next look at 10:00 AM on the next stock market day. The levels are known once it opens"
    done = summary(got["trades"])
    agents["journal"] = {"view": "none", "says": f"{done['trades']} closed trades under these rules" + (f", {done['won_pct']}% won, {done['average_r']:+.2f}R on average" if done["trades"] > 1 else "")}
    held_back = day.closed_for_news(pd.DatetimeIndex([now]), holds(folder).get("SPY", ()), fed=False)[0]
    agents["calendar"] = {"view": "none", "says": "News hold: no new trades now" if held_back else "No news hold right now"}
    agents["calendar"]["says"] += f". Day type on {x['date'].date()}: {kinds[x['date']]}"
    unit = b5["close"].groupby(day.clock("SPY", b5.index)[0]).last().pct_change().tail(breakaway.DAYS).std()
    share = min(breakaway.CAP, breakaway.RISK / unit)
    agents["planner"] = {"view": ("up" if p["side"] > 0 else "down") if p else "flat", "says": f"{plan}. Size {100 * share:.0f}% of the account"[:199]}
    agents["alerts"] = {"view": "none", "says": f"Emergency stop at {p['stop']:.2f}, last price {got['last']['SPY']:.2f}" if p else f"No position. A normal day moves {100 * unit:.2f}%; the emergency stop sits three times that away"}
    agents.update(told[0])                            # the big size is the main trade; version 3's own numbers are in the fields below
    position = {"side": side(p["side"]), "qty": p["qty"], "entry": round(p["entry"], 2), "stop": round(p["stop"], 2), "target": None, "opened": iso(p["opened"]),
                "why": p["why"], "on_tradingview": ("SPY", iso(p["opened"])) in sent} if p else None
    opening = next((x["equity"] for x in reversed(rows) if x["day"] < str(today.date())), begin["peak"])
    live = {"written": iso(now), "next_check": iso((now - pd.Timedelta(minutes=3)).floor("h") + pd.Timedelta(minutes=63)), "check_every_min": EVERY, "equity": round(got["equity"], 2),
            "day_pnl_usd": round(got["equity"] - opening, 2), "day_trades": sum(x["closed_utc"][:10] == str(today.date()) for x in trips),
            "status": "stopped" if got["stopped"] else "trading", "rules": RULES, "strategy": STRATEGY, "result": done,
            "markets": {"SPY": {"position": position, "plan": plan, "day_type": kinds[x["date"]], "day_type_of": str(x["date"].date()), "decided": iso(got["plan"]["SPY"].index[-1]), "agents": agents}}}
    board = {"written": str(now)[:16], "equity": live["equity"], "stopped": got["stopped"], "size_dial": 0.5 if got["half"] else 1.0,
             "holding_pct": {"SPY": round(100 * p["side"] * p["qty"] * got["last"]["SPY"] / got["equity"], 2)} if p else {}, "open_orders": {},
             "last_price": {"SPY": [str(b5.index[-1])[:16], round(float(b5["close"].iloc[-1]), 2)]}, "review": {}}
    (folder / "board.json").write_text(json.dumps(board, indent=1))
    (folder / "live.json").write_text(json.dumps(live, indent=1))
    print(json.dumps({k: live[k] for k in ("written", "equity", "day_pnl_usd", "status", "result")}))
    print(plan)
    if p:
        print("OPEN SPY", side(p["side"]), p["qty"], "at", round(p["entry"], 2), "stop", round(p["stop"], 2), "since", iso(p["opened"]), "-", p["why"])
    for x in trips[len(old):]:
        print("NEW CLOSED TRADE", json.dumps(x))
    try:
        import tjr
        tjr.record(folder / "tjr", bars["1m"]["SPY"], holds(folder).get("SPY", ()), big.sizes(folder.parent / "quant-desk" / "sizes.csv"), on_time(folder, "tjr_orders.csv"), now)
    except Exception as e:                            # TJR's own account: a problem there never stops the team
        print("TJR FAILED:", type(e).__name__, e)
    store.refresh(folder / "bars", now)               # hourly prices for the cockpit's long charts


def replay(folder, out):
    """Every stored day, decided and filled on 5-minute prices. For watching, never counted."""
    b = pd.read_csv(Path(folder) / "daybars" / "SPY-5m.csv", index_col=0)
    b.index = pd.to_datetime(b.index, utc=True)
    got = breakaway.run({"SPY": b.astype(float)}, {"SPY": b.astype(float)}, b.index[0], 100_000.0)
    e = got["days"]
    print(summary(got["trades"]), "equity", round(got["equity"]), "fall %.2f%%" % (100 * (1 - e / e.cummax()).max()), "days", len(e))
    write_rows(Path(out), round_trips(got["trades"]))


if __name__ == "__main__":
    if "--replay" in sys.argv:
        replay(sys.argv[1], sys.argv[3])
    else:
        main(sys.argv[1])
