"""The half-hourly breakaway published by Zarattini, Aziz and Barbon, without quiet days. Rules in DAY_RULES.md. Pure."""

import day
import numpy as np
import pandas as pd
import playbook

RISK, CAP, DAYS, STOP = 0.0025, 0.50, 14, 3          # one normal day's move, largest position, sessions looked back, emergency stop
CENT = 0.01                                          # cost a share, each side
LOOKS = range(600, 931, 30)                          # 10:00 to 15:30 New York


def cost(m, qty, price):
    return CENT * qty


def table(b):
    """Everything the rule needs, on every 5-minute bar, from bars finished by then."""
    date, minute = day.clock("SPY", b.index)
    c = b["close"]
    d = pd.DataFrame({"close": c, "date": date, "minute": minute + 5}, b.index)
    first = b["open"].groupby(date).transform("first")
    last = c.groupby(date).last()
    before = last.shift()
    d["open"], d["before"] = first, before.reindex(date).to_numpy()
    away = (c / first - 1).abs()
    # the last 14 sessions that had this time of day: short sessions have no afternoon
    d["usual"] = away.groupby(minute).transform(lambda x: x.shift().rolling(DAYS).mean())
    d["top"] = np.maximum(d["open"], d["before"]) * (1 + d["usual"])
    d["bottom"] = np.minimum(d["open"], d["before"]) * (1 - d["usual"])
    v = b["volume"].clip(lower=0)
    d["average"] = ((b["high"] + b["low"] + c) / 3 * v).groupby(date).cumsum() / v.groupby(date).cumsum().replace(0, np.nan)
    d["average"] = d["average"].fillna(c)
    d["unit"] = last.pct_change().rolling(DAYS).std().shift().reindex(date).to_numpy()   # one normal day, known at the open
    return d.set_axis(b.index + day.BAR)


def plan(b, holds=(), reports=()):
    """The looks: one row for every half hour, 10:00 to 15:30."""
    d = table(b)
    kinds = playbook.by_day(d, reports)
    d = d[d["minute"].isin(LOOKS)].copy()
    ready = d[["top", "bottom", "unit"]].notna().all(axis=1) & (d["unit"] > 0)
    ready &= ~d["date"].map(kinds).isin(playbook.STAY_OUT)
    up = (d["close"] > d[["top", "average"]].max(axis=1)) & ready
    down = (d["close"] < d[["bottom", "average"]].min(axis=1)) & ready
    d["score"] = d["want"] = up.astype(float) - down.astype(float)
    d["count"], d["hour"] = 2.0, STOP * d["unit"]
    d["share"] = np.minimum(CAP, RISK / d["unit"])
    d["news"] = day.closed_for_news(d.index, holds, fed=False)
    _, closing = day.windows("SPY", d.index)
    d["open_ok"], d["must_close"] = ~closing, closing
    return {"SPY": d}


def next_levels(b, now):
    """The next look and, once today is open, the prices that would make the team trade there."""
    today, minute = (x[0] for x in day.clock("SPY", pd.DatetimeIndex([now])))
    date, start = day.clock("SPY", b.index)
    if today not in date:
        return None
    coming = [x for x in LOOKS if x > minute]
    if not coming or day.windows("SPY", pd.DatetimeIndex([now]))[1][0]:
        return None
    now_rows = date == today
    first, before = b["open"][now_rows].iloc[0], b["close"][date < today].iloc[-1]
    away = (b["close"] / b["open"].groupby(date).transform("first") - 1).abs()
    usual = away[(start == coming[0] - 5) & (date < today)].tail(DAYS).mean()
    return coming[0], max(first, before) * (1 + usual), min(first, before) * (1 - usual)


def plainly(x):
    """The generic reasons of the account, in this rule's words."""
    x["why" if "why" in x else "why_in"] = "%s the day's usual band and average price" % ("above" if x["side"] > 0 else "below")
    if x.get("why_out", "").startswith("planner: score"):
        x["why_out"] = "planner: no longer %s the band and average price" % ("above" if x["side"] > 0 else "below")


def run(bars, minutes, start, equity, holds=None, peak=None, reports=()):
    p = plan(bars["SPY"], (holds or {}).get("SPY", ()), reports)
    got = {**day.trade(p, {"SPY": minutes["SPY"]}, start, equity, day.FULL, peak, cost=cost), "plan": p}
    for x in [*got["trades"], *got["held"].values()]:
        plainly(x)
    return got


def afternoon_short(b, start):
    """An idea on trial, never traded: down a normal day's move at 14:00, short the next price, out at 15:55. $100,000 a trade."""
    d, out = table(b), []
    d = d[(d.index >= start) & (d["minute"] == 840) & ~d["date"].isin(day.EARLY)]
    for t, x in d[d["close"] <= d["before"] * (1 - d["unit"])].iterrows():
        rest = b[(b.index >= t) & (b.index <= t + pd.Timedelta(minutes=115))]
        if len(rest) and rest.index[0] == t and rest.index[-1] == t + pd.Timedelta(minutes=115):
            entry, leave = rest["open"].iloc[0], rest["open"].iloc[-1]
            out.append({"day": str(x["date"].date()), "entry": round(entry, 2), "exit": round(leave, 2),
                        "after_costs_pct": round(100 * (1 - leave / entry - 2 * CENT / entry), 3)})
    return out
