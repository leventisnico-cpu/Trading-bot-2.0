"""TJR's entry on SPY, with its own practice account. Rules in TJR_RULES.md. Never counted for going live."""

import csv
import json
from dataclasses import replace

import breakaway
import day
import day_live
import pandas as pd
import store
from tjr_rules import Bar, Params, TjrSweep

ACCOUNT, RISK, FAR, FAIL, JUMP = 100_000.0, 0.005, 1.5, 0.06, 0.006
START, OUT, NY = pd.Timestamp("2027-01-04"), 660, "America/New_York"
FUTURES = {"NAS100": "NQ%3DF", "US500": "ES%3DF"}
MINUTE = pd.Timedelta(minutes=1)


def refresh(folder, now):
    """Finished 1-minute bars of both futures, kept as first seen. Returns None when a hole can no longer be filled."""
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, symbol in FUTURES.items():
        path = folder / f"{name}-1m.csv"
        raw = store.fetch(symbol, "7d", store.URL.replace("1h", "1m") + "&includePrePost=true")
        new = pd.DataFrame(raw["indicators"]["quote"][0], pd.to_datetime(raw["timestamp"], unit="s", utc=True))[store.COLUMNS].dropna()
        new = new[~new.index.duplicated()].sort_index()
        new = new[(new.index == new.index.floor("1min")) & (new.index + MINUTE + day_live.PATIENCE <= now)]
        old = None
        if path.exists():
            old = pd.read_csv(path, index_col=0)
            old.index = pd.to_datetime(old.index, utc=True)
            if len(new) and new.index[0] > old.index[-1] + MINUTE:
                print("TJR STOPPED: futures prices are missing after", old.index[-1])
                return None
            new = new[new.index > old.index[-1]]
        if len(new):
            new.to_csv(path, mode="a", header=old is None)
        out[name] = (pd.concat([old, new]) if old is not None else new).astype(float)
    return out


def contract_change(futures, spy):
    """The bar after the last jump of a future that SPY did not make."""
    last = None
    for b in futures.values():
        near = b.index.to_series().diff() == MINUTE
        move = (b["close"] / b["close"].shift() - 1).where(near)
        for t in move.index[move.abs() >= JUMP]:
            same = spy["close"].get(t), spy["close"].get(t - MINUTE)
            if None in same or abs(same[0] / same[1] - 1) < JUMP / 2:
                last = max(last or t, t)
    return last


def signals(futures, after=None):
    """The frozen rules on both futures, minute by minute. A signal without a target far enough away is no trade."""
    rows = sorted((t, name, *x) for name, b in futures.items() for t, *x in b[["open", "high", "low", "close"]].itertuples() if after is None or t >= after)
    rules, out = TjrSweep(replace(Params(), fresh_break=True)), []
    for t, name, *x in rows:
        s = rules.on_bar(Bar(name, t.to_pydatetime(), *x))
        if s:
            g = 1 if s.side == "long" else -1
            target = next((x for x in s.targets if g * (x - s.entry) / abs(s.entry - s.stop) >= FAR), None)
            if target is not None:
                out.append((pd.Timestamp(s.ts), g, s, target))
    return out


def trade(futures, spy, start=START, holds=(), times=None, after=None):
    """Every trade since the start, one a day. Returns the account; `held` is a trade whose end is not known yet."""
    equity = best = ACCOUNT
    trades, held = [], None
    for t, g, s, target in signals(futures, after):
        local = t.tz_convert(NY)
        date = local.normalize().tz_localize(None)
        if date < start or equity <= best * (1 - FAIL) or day.closed_for_news(pd.DatetimeIndex([t]), holds, fed=False)[0] or t not in spy.index:
            continue
        close = (local.normalize() + pd.Timedelta(minutes=OUT)).tz_convert("UTC")
        entry, away = float(spy["open"][t]), abs(s.entry - s.stop) / s.entry
        qty = float(int(min(RISK / away, (times or {}).get(date, 1.9)) * equity / entry))
        b, x = futures[s.symbol], None
        begun, stop = float(b["open"].get(t, s.entry)), s.stop
        for m, r in b[(b.index >= t) & (b.index < close)].iterrows():
            if (r["low"] <= stop) if g > 0 else (r["high"] >= stop):
                x = m, "the index is back at the entry" if stop == begun else "the index hit its stop"
            elif (r["high"] > target) if g > 0 else (r["low"] < target):
                x = m, "the index hit its target"
            if x:
                break
            if (r["high"] > s.targets[0]) if g > 0 else (r["low"] < s.targets[0]):
                stop = begun
        p = {"market": "SPY", "side": g, "qty": qty, "entry": entry, "opened": t, "index": s.symbol, "risk": qty * entry * away, "stop": entry * (1 - g * away), "target": entry * (1 + g * abs(target - s.entry) / s.entry),
             "why_in": f"TJR: swept {s.swept:.2f} on the {'Nasdaq 100' if s.symbol == 'NAS100' else 'S&P 500'}, then turned"}
        if x and x[0] in spy.index:
            p.update(exit=float(spy["close"][x[0]]), closed=x[0] + MINUTE, why_out=f"planner: {x[1]}")
        elif not x and b.index[-1] >= close - MINUTE and close in spy.index:   # the index is known up to 11:00
            p.update(exit=float(spy["open"][close]), closed=close, why_out="planner: out by 11:00 AM")
        else:
            held = p
            continue
        p["gross"] = g * qty * (p["exit"] - entry)
        p["pnl"] = p["gross"] - breakaway.cost("SPY", qty, entry) - breakaway.cost("SPY", qty, p["exit"])
        p["r"] = p["pnl"] / p["risk"]
        equity += p["pnl"]
        best = max(best, equity)
        trades.append(p)
    return {"equity": equity, "best": best, "stopped": equity <= best * (1 - FAIL), "trades": trades, "held": held}


def record(folder, spy, holds, times, sent, now, start=START):
    """Writes the TJR records and prints them. A problem here never touches the other accounts."""
    futures = refresh(folder / "bars", now)
    if futures is None:
        return
    got = trade(futures, spy, start, holds, times, contract_change(futures, spy))
    trips = day_live.round_trips(got["trades"], sent)
    for x, p in zip(trips, got["trades"]):
        x.update(rules="tjr", index=p["index"], target=round(p["target"], 2))
    path = folder / "daytrades.csv"
    old = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    if [(x["opened_utc"], x["side"]) for x in old] != [(x["opened_utc"], x["side"]) for x in trips[: len(old)]]:
        print("TJR STOPPED: recorded trades no longer match the prices")
        return
    day_live.write_rows(path, trips)
    p = got["held"]
    live = {"written": day_live.iso(now), "equity": round(got["equity"], 2), "status": "ended at a 6% fall" if got["stopped"] else "trading", "starts": str(start.date()), "trades": len(trips),
            "won": sum(x["pnl_usd"] > 0 for x in trips), "total_usd": round(sum(x["pnl_usd"] for x in trips), 2), "average_r": round(sum(x["r"] for x in trips) / len(trips), 2) if trips else None,
            "futures_until": day_live.iso(min(b.index[-1] for b in futures.values()) + MINUTE), "counts_for_going_live": False,
            "position": {"side": day_live.side(p["side"]), "qty": p["qty"], "entry": round(p["entry"], 2), "stop": round(p["stop"], 2), "target": round(p["target"], 2), "opened": day_live.iso(p["opened"]), "why": p["why_in"]} if p else None}
    (folder / "live.json").write_text(json.dumps(live, indent=1))
    print("TJR", json.dumps({k: live[k] for k in ("equity", "status", "trades", "won", "total_usd", "futures_until")}))
    if p:
        print("TJR OPEN SPY (its end is not known yet)", json.dumps(live["position"]))
    for x in trips[len(old):]:
        print("TJR NEW CLOSED TRADE", json.dumps(x))
