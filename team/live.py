"""The team's practice account. No broker, no real money.

python3 team/live.py /mnt/project-files/team/ [--fire AGENT --version N]

Adds finished hours to bars/, then works the account out again from its start. Because hours are never
rewritten, neither are the trades. Writes days.csv, trades.csv and board.json (what each agent says now).
"""

import csv
import json
import sys
from pathlib import Path

import pandas as pd

import store
import team

EQUITY, STOP_AT, FIRE_T, MIN_DAYS = 100_000.0, 10.0, -2.0, 40
SEATS = Path(__file__).parent / "seats.json"


def account(bars, history, without=None, always=False):
    """Every stretch between two changes of agents, joined. Holdings, stops and waiting times carry over."""
    daily, fills, carry, got = [], [], {}, None
    for i, h in enumerate(history):
        start = pd.Timestamp(h["from"])
        end = pd.Timestamp(history[i + 1]["from"]) if i + 1 < len(history) else None
        part = {m: b[b.index < end] for m, b in bars.items()} if end is not None else bars
        seats = {**h["seats"], without: 0} if without else h["seats"]
        got = team.run(part, seats, start, always, carry)
        daily.append(got["daily"])
        fills += got["fills"]
        carry = got["state"]
    d = pd.concat(daily)
    return {**got, "daily": d.groupby(d.index).sum(), "fills": fills, "segments": len(history)}


def rows(daily, hold):
    """One row a day until the loss limit is reached."""
    out, equity, always, peak = [], EQUITY, EQUITY, EQUITY
    for d, r in daily.items():
        equity, always = equity * (1 + r), always * (1 + hold.get(d, 0.0))
        peak = max(peak, equity)
        out.append({"day": str(d.date()), "equity": round(equity, 2), "always_long_equity": round(always, 2),
                    "fall_pct": round(100 * (1 - equity / peak), 2)})
        if out[-1]["fall_pct"] >= STOP_AT:
            break
    return out


def append(path, new):
    old = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    for a, b in zip(old, new):
        if a["day"] != b["day"] or abs(float(a["equity"]) - b["equity"]) > 1:
            return "STOPPED: %s no longer matches the prices (%s recorded, %s now)" % (a["day"], a["equity"], b["equity"])
    if len(old) > len(new):
        return "STOPPED: more days recorded than worked out"
    if new[len(old):]:
        with path.open("a", newline="") as f:
            w = csv.DictWriter(f, list(new[0]))
            if not old:
                w.writeheader()
            w.writerows(new[len(old):])
    return ""


def review(bars, history, full, today):
    """What each agent has added since it was hired, on finished days."""
    out = {}
    for a in team.AGENTS:
        version = history[-1]["seats"][a]
        since = history[-1]["from"]
        for h in reversed(history):
            if h["seats"][a] != version:
                break
            since = h["from"]
        if not version:
            out[a] = {"version": 0, "verdict": "SEAT EMPTY"}
            continue
        diff = (full["daily"] - account(bars, history, without=a)["daily"]).fillna(0)
        diff = diff[(diff.index >= pd.Timestamp(since).normalize()) & (diff.index < today)]
        t = team.difference_t(diff, 0 * diff)
        fire = len(diff) >= MIN_DAYS and t <= FIRE_T
        out[a] = {"version": version, "since": since, "days": len(diff), "adds_pct": round(100 * float(diff.sum()), 2),
                  "t": float(t), "verdict": "FIRE" if fire else "KEEP"}
    return out


def main(folder, fire=None, version=None):
    folder, now = Path(folder), pd.Timestamp.now("UTC")
    bars = store.refresh(folder / "bars", now)
    path = folder / "seats.json"
    history = json.loads(path.read_text()) if path.exists() else []
    if not history or fire:
        seats = dict(history[-1]["seats"]) if history else json.loads(SEATS.read_text())
        if fire:
            assert fire in team.AGENTS, fire
            seats[fire] = version
        history.append({"from": str(now.ceil("h")), "seats": seats})
        path.write_text(json.dumps(history, indent=1))
    full = account(bars, history)
    today = now.normalize() if now.hour or now.minute >= 15 else now.normalize() - pd.Timedelta(days=1)
    done = full["daily"][full["daily"].index < today]
    table = rows(done, account(bars, history, always=True)["daily"])
    problem = append(folder / "days.csv", table)
    stopped = bool(table) and table[-1]["fall_pct"] >= STOP_AT
    if problem:
        print(problem)
        return
    live = full["daily"] if not stopped else done.iloc[:len(table)]
    equity = EQUITY * float((1 + live).prod())
    last = pd.Timestamp(table[-1]["day"], tz="UTC") + pd.Timedelta(days=1) if stopped else now
    fills = [f for f in full["fills"] if f[0] < last]
    with (folder / "trades.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_utc", "market", "side", "pct_of_account", "price", "why"])
        w.writerows([str(t)[:16], m, "buy" if x > 0 else "sell", round(100 * abs(x), 2), round(p, 4), why] for t, m, x, p, why in fills)
    votes = {m: {a: round(float(x), 2) for a, x in v.items()} for m, v in full["votes"].items()}
    board = {"written": str(now)[:16], "equity": round(equity, 2), "stopped": stopped, "seats": history[-1]["seats"],
             "team_score": {m: round(float(x), 2) for m, x in full["scores"].items()}, "votes": votes,
             "say": {a: round(float(x), 2) for a, x in full["weights"].iloc[-1].items()} if full["weights"] is not None else {},
             "holding_pct": {m: round(100 * float(x), 2) for m, x in full["holding"].items() if x and not stopped},
             "open_orders": {} if stopped else {m: {"target_pct": round(100 * float(x), 2), "why": why, "after": str(bars[m].index[-1])[:16]}
                                                for m, (x, why) in full["orders"].items()},
             "last_price": {m: [str(b.index[-1])[:16], round(float(b["close"].iloc[-1]), 2)] for m, b in bars.items()},
             "review": review(bars, history, full, today)}
    (folder / "board.json").write_text(json.dumps(board, indent=1))
    print(json.dumps({k: board[k] for k in ("written", "equity", "stopped", "holding_pct", "open_orders", "team_score")}))
    for a, x in board["review"].items():
        print(a, json.dumps(x))
    print("days %d, trades %d" % (len(table), len(fills)))


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--fire" in args:
        main(args[0], args[args.index("--fire") + 1], int(args[args.index("--version") + 1]))
    else:
        main(args[0])
