"""The team's big-size practice account: positions of about 1.9 times the account, gap and go added. Rules in BIG_SIZE.md. Never counted for going live."""

import csv
import json

import breakaway
import day
import day_live
import numpy as np
import pandas as pd
import playbook

ACCOUNT, TIMES, MOST, GAP = 100_000.0, 1.9, 2.0, 0.5
SIZED_FROM = pd.Timestamp("2027-01-04")               # from then the movement forecast sets the size (Nico, 2026-12-31)
OUT = 660                                            # 11:00 New York: everything is closed, nothing new (Nico, 2026-12-31)
LIMITS = 0.03, 1.0, 1.0, 0.06                        # done for the day, half size (off), back to full (off), attempt failed


def sizes(path):
    """{day: times the account} from the quant desk. Only rows written before that day's 10:00 look count, never above 2.0 times."""
    out = {}
    for x in csv.DictReader(path.open(newline="")) if path.exists() else []:
        d, t = pd.Timestamp(x["day"]), float(x["times_account"])
        if d >= SIZED_FROM and 0 < t and pd.Timestamp(x["written_utc"]) < (d + pd.Timedelta(hours=10)).tz_localize("America/New_York"):
            out.setdefault(d, min(t, MOST))
    return out


def plan(b, holds=(), reports=(), times=None):
    """Gap-and-go days: one look at 10:00, then out on a close back through the open. Other days: the half-hourly breakaway."""
    d = breakaway.table(b)
    d = d[d["minute"] >= 600]
    ten = d[d["minute"] == 600].set_index("date")
    gap = ten["open"] / ten["before"] - 1
    way = np.sign(gap).where((ten["unit"] > 0) & (gap.abs() >= GAP * ten["unit"]) & (np.sign(gap) * (ten["close"] - ten["open"]) > 0), 0)
    way = d["date"].map(way).fillna(0)
    g = d[way != 0].copy()
    g["way"] = way[way != 0]
    inside = (g["way"] * (g["close"] - g["open"]) >= 0).astype(int).groupby(g["date"]).cummin()
    g["score"] = g["way"] * inside
    g["want"] = g["score"].where(g["minute"] == 600, 0)
    rest = breakaway.plan(b, holds, reports)["SPY"]
    rest = rest[~rest["date"].isin(g["date"])]
    out = pd.concat([g, rest]).sort_index()
    out["way"] = out["way"].fillna(0)
    out["count"], out["hour"], out["share"] = 2.0, breakaway.STOP * out["unit"], out["date"].map(times or {}).astype(float).fillna(TIMES)
    out["news"] = day.closed_for_news(out.index, holds, fed=False)
    _, closing = day.windows("SPY", out.index)
    closing = closing | (out["minute"] >= OUT).to_numpy()
    out["open_ok"], out["must_close"] = ~closing, closing
    return {"SPY": out}


def run(bars, minutes, start, holds=None, reports=(), times=None):
    """Attempts one after the other: each starts with $100,000 and fails at a 6% fall from its best; the next starts the next day."""
    p, attempts = plan(bars["SPY"], (holds or {}).get("SPY", ()), reports, times), []
    gaps = p["SPY"].groupby("date")["way"].first()
    opened = lambda t: day.clock("SPY", pd.DatetimeIndex([t]))[0][0]
    while True:
        got = day.trade(p, minutes, start, ACCOUNT, day.FULL, cost=breakaway.cost, limits=LIMITS)
        for x in [*got["trades"], *got["held"].values()]:
            breakaway.plainly(x)
            if x.get("why_out") == "planner: the day ends":
                x["why_out"] = "planner: out by 11:00 AM"
            if gaps[opened(x["opened"])]:
                x["why" if "why" in x else "why_in"] = "gap and go: gapped %s and kept going until 10:00" % ("up" if x["side"] > 0 else "down")
                if x.get("why_out", "").startswith("planner: no longer"):
                    x["why_out"] = "planner: closed back through the day's open"
        attempts.append({**got, "start": start})
        if not got["stopped"] or got["held"]:
            return attempts, p["SPY"]
        start = (opened(got["trades"][-1]["closed"]) + pd.Timedelta(days=1)).tz_localize("America/New_York").tz_convert("UTC")


def record(folder, bars, start, holds, reports, sent, now):
    """Writes the big-size records. Returns what the agents say about them and what goes in their messages."""
    folder.mkdir(exist_ok=True)
    times = sizes(folder.parent.parent / "quant-desk" / "sizes.csv")
    attempts, p = run(bars["5m"], bars["1m"], start, holds, reports, times)
    b = bars["5m"]["SPY"]
    kinds = playbook.by_day(breakaway.table(b), reports)
    trips = []
    for n, a in enumerate(attempts, 1):
        for x in day_live.round_trips(a["trades"], sent):
            x.update(rules="big", attempt=n, strategy="gap and go" if x["why_in"].startswith("gap") else "half-hourly breakaway")
            trips.append(x)
    path = folder / "daytrades.csv"
    old = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    if [(x["opened_utc"], x["side"]) for x in old] != [(x["opened_utc"], x["side"]) for x in trips[: len(old)]]:
        print("BIG STOPPED: recorded trades no longer match the prices")
        return
    day_live.write_rows(path, trips)
    rows = [{"attempt": n, "started": str(a["start"].date()), "ended": str(a["trades"][-1]["closed"].date()) if a["stopped"] and not a["held"] else "",
             "equity": round(a["equity"], 2), "best": round(a["peak"], 2), "trades": len(a["trades"]),
             "worst_day_pct": round(100 * float((a["days"] / a["days"].shift(fill_value=ACCOUNT) - 1).min()), 2) if len(a["days"]) else 0.0} for n, a in enumerate(attempts, 1)]
    day_live.write_rows(folder / "attempts.csv", rows)
    a, x = attempts[-1], p.iloc[-1]
    held = a["held"].get("SPY")
    today = day.clock("SPY", pd.DatetimeIndex([now]))[0][0]
    ahead = breakaway.next_levels(b, now)
    size = times.get(today, TIMES)
    sized = f"{size:.2f} times the account" + (", set by the movement forecast" if today in times else "")
    over = x["date"] == today and x["minute"] >= OUT
    if a["stopped"]:
        text = "This attempt has failed at a 6% fall. A new one starts with $100,000 on the next stock market day"
    elif over or (ahead and ahead[0] >= OUT and not held):
        text = "Done for today: out by 11:00 AM. Next look at 10:00 AM on the next stock market day"
    elif ahead and ahead[0] >= OUT:
        text = "Holding until 11:00 AM at the latest"
    elif ahead and x["date"] == today and x["way"]:
        text = "Gap and go day: one trade, out on a 5-minute close back through the open at %.2f, or at 11:00 AM" % x["open"]
    elif ahead and x["date"] == today:
        text = "Quiet day: no more trades today" if kinds[today] in playbook.STAY_OUT else f"No gap and go today. Next half-hourly look: long above {ahead[1]:.2f}, short below {ahead[2]:.2f}, if the average price agrees"
    elif ahead:
        text = "At 10:00 AM: gap and go if the opening gap is big enough and still growing, otherwise the half-hourly breakaway"
    else:
        local = now.tz_convert("America/New_York")
        due = local.dayofweek < 5 and local.hour < 10 and x["date"] < today
        text = "First look today at 10:00 AM, if the stock market is open" if due else "Next look at 10:00 AM on the next stock market day"
    mine = [t for t in trips if t["closed_utc"][:10] == str(today.date())]
    won, lost = ([t["pnl_usd"] for t in trips if (t["pnl_usd"] > 0) == w] for w in (True, False))
    mean = lambda v: round(sum(v) / len(v), 2) if v else None
    live = {"written": day_live.iso(now), "equity": round(a["equity"], 2), "attempt": len(attempts), "failed_attempts": sum(bool(r["ended"]) for r in rows),
            "status": "attempt failed" if a["stopped"] else "trading", "position_size": f"{sized}, about ${size * a['equity']:,.0f}", "plan": text,
            "day_trades": len(mine), "day_closed_pnl_usd": round(sum(t["pnl_usd"] for t in mine), 2), "day_target_usd": 1000,
            "result": {"trades": len(trips), "total_usd": round(sum(won) + sum(lost), 2), "average_usd": mean(won + lost), "average_win_usd": mean(won), "average_loss_usd": mean(lost), "won": len(won)},
            "position": {"side": day_live.side(held["side"]), "qty": held["qty"], "entry": round(held["entry"], 2), "stop": round(held["stop"], 2), "opened": day_live.iso(held["opened"]), "why": held["why"],
                         "open_pnl_usd": round(held["side"] * held["qty"] * (a["last"]["SPY"] - held["entry"]), 2), "on_tradingview": ("SPY", day_live.iso(held["opened"])) in sent} if held else None,
            "counts_for_going_live": False}
    (folder / "live.json").write_text(json.dumps(live, indent=1))
    print("BIG", json.dumps({k: live[k] for k in ("equity", "attempt", "status", "result")}))
    print("BIG", text)
    if over:
        print(f"BIG TODAY {live['day_closed_pnl_usd']:+,.2f} dollars from {len(mine)} trades, measured against Nico's 1,000 a day (a yardstick: never a reason to trade more or bigger)")
    if held:
        print("BIG OPEN SPY", json.dumps(live["position"]))
    for t in trips[len(old):]:
        print("BIG NEW CLOSED TRADE", json.dumps(t))
    says = {"planner": {"view": day_live.side(held["side"]).replace("long", "up").replace("short", "down") if held else "flat", "says": f"{text}. Size {sized}"[:199]},
            "alerts": {"view": "none", "says": f"Emergency stop at {held['stop']:.2f}, last price {a['last']['SPY']:.2f}" if held else "No position. The emergency stop sits three normal days away; the attempt fails at a 6% fall"},
            "journal": {"view": "none", "says": f"{len(trips)} closed big trades, {len(won)} won, result {sum(won) + sum(lost):+,.0f} dollars after costs, attempt {len(attempts)}"}}
    return says, {"trades": [t for a in attempts for t in a["trades"]], "held": a["held"], "notes": [n for a in attempts for n in a["notes"]], "gaps": set(p["date"][p["way"] != 0])}
