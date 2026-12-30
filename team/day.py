"""The ten agents as day traders, long and short. Rules in DAY_RULES.md. Pure: prices in, results out."""

import numpy as np
import pandas as pd
from team import FED

MARKETS = ("SPY", "BTC-USD")
VOTERS = ("scanner", "movers", "bigmoney", "timemachine", "analytics", "research")
AGENTS = VOTERS + ("journal", "calendar", "planner", "alerts")
FULL = dict.fromkeys(AGENTS, 1)
COST = {"SPY": 0.0001, "BTC-USD": 0.0005}
CAP = {"SPY": 0.60, "BTC-USD": 0.40}
BAR, HOUR = pd.Timedelta(minutes=5), 12
LEVEL, LEAST, RISK = 0.6, 3, 0.0025
DAY_LOSS, HALF_AT, FULL_AT, STOP_AT = LIMITS = 0.01, 0.04, 0.02, 0.06
EARLY = pd.to_datetime(["2023-07-03", "2023-11-24", "2024-07-03", "2024-11-29", "2024-12-24", "2025-07-03", "2025-11-28", "2025-12-24",
                        "2026-11-27", "2026-12-24", "2027-11-26", "2028-07-03", "2028-11-24"])   # stock market closes at 13:00
REST = pd.Timedelta(minutes=30)


def clock(m, idx):
    """Trading day and minutes since midnight, in the market's own time."""
    t = idx.tz_convert("America/New_York" if m == "SPY" else "UTC")
    return t.normalize().tz_localize(None), (t.hour * 60 + t.minute).to_numpy()


def windows(m, idx):
    """At these moments: may a trade be opened, must everything be closed?"""
    date, minute = clock(m, idx)
    if m == "SPY":
        end = np.where(date.isin(EARLY), 780, 960)
        return (minute >= 600) & (minute <= end - 60), (minute >= end - 5) | (minute < 570)
    return (minute >= 30) & (minute <= 1380), minute >= 1435


def lasting(x, bars):
    return x.replace(0, np.nan).ffill(limit=bars - 1).fillna(0)


def votes(bars, seats):
    """{market: (votes, what each voter saw)} by 5-minute bar. Each bar uses only bars finished by then."""
    out = {}
    hour_move = {m: b["close"].pct_change(HOUR) for m, b in bars.items()}
    normal = {}
    for m, b in bars.items():
        day = 288 if m != "SPY" else 78
        normal[m] = b["close"].pct_change().rolling(5 * day, min_periods=2 * day).std()
    for m, b in bars.items():
        c, r, one = b["close"], b["close"].pct_change(), normal[m]
        hour = one * HOUR ** 0.5
        date, minute = clock(m, b.index)
        v, saw = pd.DataFrame(0.0, b.index, list(VOTERS)), pd.DataFrame(index=b.index)
        saw["close"], saw["hour"] = c, hour
        saw["high"], saw["low"] = b["high"].shift().rolling(HOUR).max(), b["low"].shift().rolling(HOUR).min()
        v["scanner"] = lasting((c > saw["high"]).astype(float) - (c < saw["low"]).astype(float), 6)
        saw["move"] = r / one.shift()
        v["movers"] = lasting(np.sign(r).where(saw["move"].abs() > 3, 0).fillna(0), 6)
        typical = (b["high"] + b["low"] + c) / 3
        w = b["volume"].clip(lower=0) if m == "SPY" else pd.Series(1.0, b.index)
        saw["average"] = (typical * w).groupby(date).cumsum() / w.groupby(date).cumsum().replace(0, np.nan)
        gap = c / saw["average"] - 1
        v["bigmoney"] = np.sign(gap).where(gap.abs() > 0.1 * hour, 0).fillna(0)
        ahead = c.shift(-HOUR) / c - 1                # used only through earlier days at the same time
        past = ahead.groupby(minute).shift(1)
        mean = past.groupby(minute).transform(lambda x: x.rolling(20, min_periods=10).mean())
        sd = past.groupby(minute).transform(lambda x: x.rolling(20, min_periods=10).std())
        saw["usual"], saw["usual_t"] = mean, mean / sd * 20 ** 0.5
        v["timemachine"] = np.sign(mean).where(saw["usual_t"].abs() > 1, 0).fillna(0)
        first = b["open"].groupby(date).transform("first")
        before = c.groupby(date).last().shift().reindex(date).to_numpy()
        away = (c / first - 1).abs().groupby(minute).shift(1)
        band = away.groupby(minute).transform(lambda x: x.rolling(14, min_periods=10).mean())
        saw["top"], saw["bottom"] = np.fmax(first, before) * (1 + band), np.fmin(first, before) * (1 - band)
        v["analytics"] = (c > saw["top"]).astype(float) - (c < saw["bottom"]).astype(float)
        saw["other"] = 0.0
        for o in bars:
            if o != m:
                x = hour_move[o].reindex(b.index)     # empty while the other market is closed
                saw["other"] = x
                v["research"] = np.sign(x).where(x.abs() > 0.5 * normal[o].reindex(b.index) * HOUR ** 0.5, 0).fillna(0)
        for a in VOTERS:
            if not seats[a]:
                v[a] = 0.0
        out[m] = v, saw
    return out


def say(bars, ballots, on=True):
    """The journal's weight for each voter, one row a day: from votes whose next hour was over before that day."""
    if not on:
        return None
    marks = []
    for m, b in bars.items():
        v, saw = ballots[m]
        ahead = (b["close"].shift(-HOUR) / b["close"] - 1) / saw["hour"]
        x = v.mul(ahead, axis=0).where(v != 0)
        known = pd.Series(b.index, b.index).shift(-HOUR) + BAR  # a fund's answer may come the next morning
        marks.append(x[known.notna()].groupby(known.dropna().dt.normalize()).mean())
    mark = pd.concat(marks).groupby(level=0).mean()
    t = mark.rolling(20, min_periods=5).mean() / mark.rolling(20, min_periods=5).std().replace(0, np.nan) * 20 ** 0.5
    w = (1 + t.fillna(0) / 2).clip(0, 2)
    w.index = w.index + pd.Timedelta(days=1)
    return w


def closed_for_news(idx, holds=(), fed=True):
    out = np.zeros(len(idx), bool)
    for d in FED if fed else ():
        t = pd.Timestamp(d + " 14:00", tz="America/New_York")
        out |= (idx >= t - pd.Timedelta(minutes=30)) & (idx < t + pd.Timedelta(minutes=60))
    for start, end in holds:
        out |= (idx >= start) & (idx < end)
    return out


def decide(bars, seats, holds=None):
    """{market: frame by moment of decision}: score, count, what the planner may do."""
    ballots = votes(bars, seats)
    weight = say(bars, ballots, seats["journal"])
    out = {}
    for m, b in bars.items():
        v, saw = ballots[m]
        end = b.index + BAR
        w = pd.DataFrame(1.0, b.index, list(VOTERS))
        if weight is not None:
            w = weight.reindex(b.index.normalize(), method="ffill").fillna(1.0).set_axis(b.index)
        total = (w * (v != 0)).sum(axis=1)
        d = saw.copy()
        d["score"] = ((w * v).sum(axis=1) / total.where(total > 0)).fillna(0)
        d["count"] = ((v != 0) & (w > 0)).sum(axis=1)
        d["news"] = closed_for_news(end, (holds or {}).get(m, ())) if seats["calendar"] else False
        d["open_ok"], d["must_close"] = windows(m, end)
        d["want"] = np.sign(d["score"]).where((d["score"].abs() >= LEVEL) & (d["count"] >= LEAST) & d["hour"].gt(0), 0)
        d["share"], d["unit"] = np.minimum(CAP[m], RISK / d["hour"]) if seats["planner"] else CAP[m], d["hour"]
        out[m] = d.join(v).set_axis(end)
        out[m].attrs["say"] = w.iloc[-1].to_dict()
    return out


def trade(plan, minutes, start, equity, seats, peak=None, ends=None, cost=lambda m, qty, price: COST[m] * qty * price, limits=LIMITS):
    """The shared account from `start`. A market in `ends` is closed at that moment and never traded again. `minutes` are the prices orders fill on. Returns trades, open positions, daily equity, notes."""
    day_loss, half_at, full_at, stop_at = limits
    peak, half = peak or equity, False
    events = []
    for m, b in minutes.items():
        b = b[b.index >= start]
        d = plan[m]
        at = d.index.searchsorted(b.index, side="right") - 1
        fresh = (at >= 0) & (b.index - d.index[np.maximum(at, 0)] < BAR)
        late = windows(m, b.index)[1]
        events += zip(b.index, [m] * len(b), b["open"], b["high"], b["low"], b["close"], np.where(fresh, at, -1), late)
    events.sort(key=lambda e: (e[0], e[1]))
    rows = {m: d[["score", "want", "hour", "open_ok", "must_close", "news", "count", "share", "unit"]].to_numpy(dtype=float) for m, d in plan.items()}
    held, done, seen, rest = {}, [], {}, {}
    last, notes, days = {}, [], {}
    today, opening, stopped = None, equity, False

    def value():
        return equity + sum(p["side"] * p["qty"] * (last[m] - p["entry"]) for m, p in held.items())

    def leave(m, t, price, why):
        nonlocal equity
        p = held.pop(m)
        fee = cost(m, p["qty"], price)
        gross = p["side"] * p["qty"] * (price - p["entry"])
        equity += gross - fee
        risk = p["qty"] * p["unit"]
        done.append({"opened": p["opened"], "closed": t, "market": m, "side": p["side"], "qty": p["qty"], "entry": p["entry"], "exit": price,
                     "stop": p["stop0"], "pnl": gross - fee - p["fee"], "gross": gross, "risk": risk, "r": (gross - fee - p["fee"]) / risk,
                     "why_in": p["why"], "why_out": why})

    for t, m, o, h, low, c, i, late in events:
        if t.normalize() != today:
            today, opening = t.normalize(), value()
        last[m] = o
        if ends and m in ends and t >= ends[m]:
            if m in held:
                leave(m, t, o, "planner: this market is no longer traded")
            continue
        p = held.get(m)
        row = rows[m][i] if i >= 0 else None
        new = row is not None and seen.get(m) != i
        if p:
            if (o - p["stop"]) * p["side"] <= 0:
                leave(m, t, o, "alerts: price opened beyond the stop")
                rest[m] = t + REST
            elif late or (new and row[4]):
                leave(m, t, o, "planner: the day ends")
            elif new and row[0] * p["side"] <= 0:
                leave(m, t, o, "planner: score %+.2f no longer agrees" % row[0])
        if new:
            seen[m] = i
            want, now = row[1], value()
            peak = max(peak, now)
            half = now <= peak * (1 - half_at) or (half and now < peak * (1 - full_at))
            stopped = stopped or now <= peak * (1 - stop_at)
            if want and m not in held and row[3] and not late:
                stop_pct = row[2]
                if stopped:
                    notes.append((t, m, "alerts", "the account is stopped at a 6% fall"))
                elif row[5]:
                    notes.append((t, m, "calendar", "no new trade around the news"))
                elif seats["alerts"] and now <= opening * (1 - day_loss):
                    notes.append((t, m, "alerts", f"no new trade today after a {100 * day_loss:.0f}% loss"))
                elif t < rest.get(m, t):
                    notes.append((t, m, "alerts", "resting 30 minutes after a stop"))
                else:
                    qty = now * row[7] * (0.5 if half else 1.0) / o
                    qty = float(np.floor(qty)) if m == "SPY" else float(np.floor(qty * 1000) / 1000)
                    if qty:
                        fee = cost(m, qty, o)
                        equity -= fee
                        stop = o * (1 - want * stop_pct) if seats["alerts"] else o * (1 - want * 0.99)
                        held[m] = {"side": int(want), "qty": qty, "entry": o, "stop": stop, "stop0": o * (1 - want * stop_pct), "opened": t, "fee": fee, "unit": o * row[8],
                                   "why": "team score %+.2f from %d votes" % (row[0], row[6])}
        p = held.get(m)
        if p and ((low <= p["stop"]) if p["side"] > 0 else (h >= p["stop"])):
            leave(m, t, p["stop"], "alerts: stop hit")
            rest[m] = t + REST
        last[m] = c
        days[today] = value()
    return {"trades": done, "held": held, "equity": value(), "days": pd.Series(days, dtype=float), "notes": notes, "half": half,
            "stopped": stopped, "last": last, "peak": peak}


def run(bars, minutes, seats, start, equity, holds=None, peak=None, ends=None):
    plan = decide(bars, seats, holds)
    return {**trade(plan, minutes, start, equity, seats, peak, ends), "plan": plan}


def words(m, d, a):
    """What one agent sees on one bar, with its numbers."""
    v = d[a] if a in VOTERS else 0
    p = "%.0f" if m != "SPY" else "%.2f"
    other = "Bitcoin" if m == "SPY" else "SPY"
    side = {1: "up", -1: "down", 0: "no view"}[int(np.sign(v))]
    n = lambda x: p % x if x == x else "n/a"
    pct = lambda x: "%+.2f%%" % (100 * x) if x == x else "n/a"
    return {
        "scanner": f"Close {n(d['close'])}; last hour's range {n(d['low'])} to {n(d['high'])}. Break kept 30 minutes: {side}",
        "movers": "Last 5 minutes moved %.1f times the normal; votes with any move over 3 for 30 minutes: %s" % (abs(d["move"]) if d["move"] == d["move"] else 0, side),
        "bigmoney": f"Price {n(d['close'])} against the day's average {n(d['average'])}: {side}",
        "timemachine": f"The next hour at this time brought {pct(d['usual'])} on average over 20 days (t {d['usual_t']:+.1f}): {side}",
        "analytics": f"The day's usual band is {n(d['bottom'])} to {n(d['top'])}, price {n(d['close'])}: {side}",
        "research": ("%s is closed: no view" % other if d["other"] != d["other"] else f"{other} moved {pct(d['other'])} in the last hour: {side}"),
    }[a]
