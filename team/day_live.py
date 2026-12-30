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

import day
import news
import numpy as np
import pandas as pd
import store

MIN_DAYS, FIRE_T, EVERY = 20, -2.0, 60
RULES = 1                                            # goes up when anything that decides entries, exits or size changes
KEY = {"SPY": "SPY", "BTC-USD": "BTC"}
STEP = {"1m": pd.Timedelta(minutes=1), "5m": pd.Timedelta(minutes=5)}
PATIENCE = pd.Timedelta(minutes=2)
STRATEGY = {
    "name": "Ten-agent day trading, long and short", "timeframe": "1m/5m",
    "idea": "Six agents vote up or down on every 5-minute bar; the team trades with the vote when most of them agree, and is flat by the day's end.",
    "entry": "Long at a team score of +0.6 or more, short at -0.6 or less, with at least 3 votes",
    "exit": "When the score reaches 0 or turns, at the stop, or at the day's end (3:55 PM Toronto, earlier when the market closes early)",
    "risk": "0.25% of the account at the stop; no new trades after a 1% loss in a day; half size at a 4% fall; all stops at 6%",
    "tested": "FAILED on 2018-2023: 3,747 SPY trades, 32% won, -0.10R a trade after costs, every year lost. A published S&P 500 day-trading rule is being tested to replace it.",
}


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
    for m in day.MARKETS:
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
        for m in day.MARKETS if x["market"] == "ALL" else [x["market"]]:
            out.setdefault(m, []).append((start, news.utc(x["to_utc"])))
    return out


def iso(t):
    return pd.Timestamp(t).strftime("%Y-%m-%dT%H:%M:%SZ")


def money(m, x):
    return f"${x:,.2f}"


def side(x):
    return "long" if x > 0 else "short"


def feed(got, start, ends=()):
    """What the agents passed to each other, in order. Every line comes from their own numbers."""
    out = []
    add = lambda t, a, b, m, kind, text: out.append({"ts": iso(t), "from": a, "to": b, "market": KEY[m], "kind": kind, "text": text[:199]})
    for m, plan in got["plan"].items():
        d = plan[(plan.index >= start) & (plan.index < dict(ends).get(m, pd.Timestamp.max.tz_localize("UTC")))]
        for a in day.VOTERS:
            for t in d.index[d[a].diff().fillna(d[a]) != 0]:
                add(t, a, "journal", m, "analysis", day.words(m, d.loc[t], a))
        change = d["want"].diff().fillna(d["want"]) != 0
        for t in d.index[change]:
            x = d.loc[t]
            who = [a for a in day.VOTERS if x[a] and np.sign(x[a]) == np.sign(x["score"])]
            if x["want"]:
                add(t, "journal", "planner", m, "signal", f"Score {x['score']:+.2f} from {x['count']:.0f} votes: go {side(x['want'])}. Agreeing: {', '.join(who)}")
                if not x["open_ok"]:
                    add(t, "planner", "team", m, "note", "Outside the hours for new trades, so no order")
            else:
                add(t, "journal", "planner", m, "signal", f"Score {x['score']:+.2f} from {x['count']:.0f} votes: not enough agreement for a new trade")
    said = None
    for t, m, a, text in got["notes"]:
        if (m, text) != said:
            add(t, a, "planner", m, "risk", text)
        said = (m, text)
    for p in got["trades"] + [{**p, "market": m, "stop": p["stop0"]} for m, p in got["held"].items()]:
        m, q = p["market"], ("%d shares" if p["market"] == "SPY" else "%.3f BTC") % p["qty"]
        add(p["opened"], "planner", "alerts", m, "order", f"{side(p['side']).capitalize()} {q} at {money(m, p['entry'])}, stop {money(m, p['stop'])}: {p['why_in'] if 'why_in' in p else p['why']}")
        if "closed" in p:
            who, why = p["why_out"].split(": ", 1)
            add(p["closed"], who, "journal", m, "fill", f"Closed {side(p['side'])} at {money(m, p['exit'])}: {why}. Result ${p['pnl']:+,.2f} ({p['r']:+.2f}R) after costs")
    order = {"analysis": 0, "signal": 1, "risk": 2, "order": 3, "fill": 4, "note": 5}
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
             "risk_usd": round(x["qty"] * abs(x["entry"] - x["stop"]), 2), "rules": RULES,
             "on_tradingview": "yes" if (KEY[x["market"]], iso(x["opened"])) in sent else "no"} for x in trades]


def on_time(folder):
    """The team trades that were really placed on TradingView in time, as the TradingView thread logged them."""
    path = folder / "tradingview" / "day_orders.csv"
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
    switch = json.loads((folder / "day_start.json").read_text())
    start, first, seats = pd.Timestamp(switch["from"]), switch["equity"], switch["seats"]
    bars = refresh(folder / "daybars", now)
    if not all(len(b[b.index >= start]) for m, b in bars["1m"].items() if m != "SPY"):
        print("no finished minute since the start yet")
        return
    stop, ends = holds(folder), {m: pd.Timestamp(t) for m, t in switch.get("ends", {}).items()}
    got = day.run(bars["5m"], bars["1m"], seats, start, first, stop, ends=ends)
    sent = on_time(folder)
    trips = round_trips(got["trades"], sent)
    old = list(csv.DictReader((folder / "daytrades.csv").open(newline=""))) if (folder / "daytrades.csv").exists() else []
    if [(x["opened_utc"], x["side"]) for x in old] != [(x["opened_utc"], x["side"]) for x in trips[: len(old)]]:
        print("STOPPED: recorded trades no longer match the prices")
        return
    write_rows(folder / "daytrades.csv", trips)
    today = now.normalize()
    rows, peak = [], switch["peak"]
    for d, e in got["days"].items():
        peak = max(peak, e)
        if d < today:
            rows.append({"day": str(d.date()), "equity": round(e, 2), "fall_pct": round(100 * (1 - e / peak), 2),
                         "trades": sum(x["closed_utc"][:10] == str(d.date()) for x in trips)})
    write_rows(folder / "days.csv", rows)
    fills = [[x["opened"], x["market"], x["side"], x["qty"], x["entry"], x["why_in"]] for x in got["trades"]]
    fills += [[x["closed"], x["market"], -x["side"], x["qty"], x["exit"], x["why_out"]] for x in got["trades"]]
    fills += [[p["opened"], m, p["side"], p["qty"], p["entry"], p["why"]] for m, p in got["held"].items()]
    with (folder / "trades.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_utc", "market", "side", "pct_of_account", "price", "why"])
        w.writerows(switch["earlier_trades"])
        w.writerows([str(t)[:16], m, "buy" if s > 0 else "sell", round(100 * q * p / first, 2), round(p, 4), why]
                    for t, m, s, q, p, why in sorted(fills, key=lambda x: x[0]))
    path = folder / "feed.jsonl"
    done = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    seen = {json.dumps(x, sort_keys=True) for x in done}
    fresh = [x for x in feed(got, start, ends) if json.dumps(x, sort_keys=True) not in seen]
    with path.open("a") as f:
        f.writelines(json.dumps(x) + "\n" for x in fresh)

    markets = {}
    for m, d in got["plan"].items():
        if m in ends and m not in got["held"]:
            continue                                 # no longer traded, only read by the research agent
        x, p = d.iloc[-1], got["held"].get(m)
        view = lambda v: "up" if v > 0 else "down" if v < 0 else "flat"
        agents = {a: {"view": view(x[a]) if seats[a] else "none", "says": day.words(m, x, a)} for a in day.VOTERS}
        w = d.attrs["say"]
        agents["journal"] = {"view": view(round(x["score"], 2)), "says": f"Team score {x['score']:+.2f} from {x['count']:.0f} votes. Weights: " + ", ".join(f"{a} {w[a]:.1f}" for a in day.VOTERS)}
        agents["calendar"] = {"view": "none", "says": "News hold: no new trades now" if x["news"] else "No Fed decision or news hold right now"}
        share = min(day.CAP[m], day.RISK / x["hour"]) if x["hour"] > 0 else 0
        plan = (f"Holding {side(p['side'])}; leaves when the score reaches 0, at the stop, or at the day's end" if p else
                "Closed for new trades now" if not x["open_ok"] else f"Waits for a score of +0.6 (long) or -0.6 (short) with 3 votes; now {x['score']:+.2f} with {x['count']:.0f}")
        agents["planner"] = {"view": side(p["side"]).replace("long", "up").replace("short", "down") if p else "flat", "says": f"{plan}. A new trade would use {100 * share:.0f}% of the account"[:199]}
        agents["alerts"] = {"view": "none", "says": f"Stop at {money(m, p['stop'])}, last price {money(m, got['last'][m])}" if p else f"No position. A stop would sit {100 * x['hour']:.2f}% from the entry"}
        markets[KEY[m]] = {"position": {"side": side(p["side"]), "qty": p["qty"], "entry": round(p["entry"], 2), "stop": round(p["stop"], 2), "target": None,
                                        "opened": iso(p["opened"]), "why": p["why"], "on_tradingview": (KEY[m], iso(p["opened"])) in sent} if p else None,
                           "plan": plan, "decided": iso(d.index[-1]), "agents": agents}
    opening = rows[-1]["equity"] if rows else first
    live = {"written": iso(now), "next_check": iso(now.floor("h") + pd.Timedelta(minutes=72)), "check_every_min": EVERY, "equity": round(got["equity"], 2),
            "day_pnl_usd": round(got["equity"] - opening, 2), "day_trades": sum(x["closed_utc"][:10] == str(today.date()) for x in trips),
            "status": "stopped" if got["stopped"] else "trading", "strategy": STRATEGY, "result": summary(got["trades"]), "markets": markets}
    review = {}
    for a in day.AGENTS:
        if not seats[a]:
            review[a] = {"version": 0, "verdict": "SEAT EMPTY"}
            continue
        other = day.run(bars["5m"], bars["1m"], {**seats, a: 0}, start, first, stop, ends=ends)
        both = pd.concat([got["days"], other["days"]], axis=1).ffill()
        diff = (both.pct_change().fillna(both / first - 1)).iloc[:, 0] - (both.pct_change().fillna(both / first - 1)).iloc[:, 1]
        diff = diff[diff.index < today]
        t = float(diff.mean() / diff.std() * len(diff) ** 0.5) if len(diff) > 1 and diff.std() else 0.0
        review[a] = {"version": seats[a], "since": switch["from"], "days": len(diff), "adds_pct": round(100 * float(diff.sum()), 2), "t": round(t, 2),
                     "verdict": "FIRE" if len(diff) >= MIN_DAYS and t <= FIRE_T else "KEEP"}
    board = {"written": str(now)[:16], "equity": live["equity"], "stopped": got["stopped"], "size_dial": 0.5 if got["half"] else 1.0, "seats": seats,
             "team_score": {m: round(float(d["score"].iloc[-1]), 2) for m, d in got["plan"].items()},
             "votes": {m: {a: float(d[a].iloc[-1]) for a in day.VOTERS} for m, d in got["plan"].items()},
             "say": {a: round(float(x), 2) for a, x in got["plan"]["BTC-USD"].attrs["say"].items()},
             "holding_pct": {m: round(100 * p["side"] * p["qty"] * got["last"][m] / got["equity"], 2) for m, p in got["held"].items()},
             "open_orders": {}, "last_price": {m: [str(b.index[-1])[:16], round(float(b["close"].iloc[-1]), 2)] for m, b in bars["1m"].items()}, "review": review}
    (folder / "board.json").write_text(json.dumps(board, indent=1))
    (folder / "live.json").write_text(json.dumps(live, indent=1))
    print(json.dumps({k: live[k] for k in ("written", "equity", "day_pnl_usd", "status", "result")}), json.dumps(board["team_score"]))
    for m, p in got["held"].items():
        print("OPEN", KEY[m], side(p["side"]), p["qty"], "at", round(p["entry"], 2), "stop", round(p["stop"], 2), "since", iso(p["opened"]), "-", p["why"])
    for x in trips[len(old):]:
        print("NEW CLOSED TRADE", json.dumps(x))
    store.refresh(folder / "bars", now)               # hourly prices for the cockpit's long charts
    print("fire:", [a for a, x in review.items() if x["verdict"] == "FIRE"] or "nobody", "| closed trades", len(trips))


def replay(folder, out):
    """Every stored day, decided and filled on 5-minute prices. For watching, not evidence for the live record."""
    bars = {}
    for m in day.MARKETS:
        b = pd.read_csv(Path(folder) / "daybars" / f"{m}-5m.csv", index_col=0)
        b.index = pd.to_datetime(b.index, utc=True)
        bars[m] = b.astype(float)
    start = bars["BTC-USD"].index[0] + pd.Timedelta(days=5)
    for name, part in (("both", bars), *((m, {m: bars[m]}) for m in bars)):
        plan = day.decide(bars, day.FULL)
        first = start if name != "SPY" else bars["SPY"].index[0]
        got = day.trade({m: plan[m] for m in part}, part, first, 100_000.0, day.FULL)
        e = got["days"]
        print(name, summary(got["trades"]), "equity", round(got["equity"]), "fall %.2f%%" % (100 * (1 - e / e.cummax()).max()), "days", len(e))
        if name == "SPY":
            write_rows(Path(out), round_trips(got["trades"]))


if __name__ == "__main__":
    if "--replay" in sys.argv:
        replay(sys.argv[1], sys.argv[3])
    else:
        main(sys.argv[1])
