"""The ten agents' parts and the shared account. Rules in RULES.md. Pure: prices in, results out."""

import numpy as np
import pandas as pd

FUNDS, COINS = ("SPY",), ("BTC-USD",)
MARKETS = FUNDS + COINS
VOTERS = ("scanner", "movers", "bigmoney", "timemachine", "analytics", "research")
AGENTS = VOTERS + ("journal", "calendar", "planner", "alerts")
FULL = dict.fromkeys(AGENTS, 1)                      # 1 first version, 2 substitute, 3 later hire, 0 empty seat
RELATED = {"SPY": ("BTC-USD",), "BTC-USD": ("SPY",)}
FED = ["2024-01-31", "2024-03-20", "2024-05-01", "2024-06-12", "2024-07-31", "2024-09-18", "2024-11-07", "2024-12-18",
       "2025-01-29", "2025-03-19", "2025-05-07", "2025-06-18", "2025-07-30", "2025-09-17", "2025-10-29", "2025-12-10",
       "2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28", "2026-12-09",
       "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15", "2027-11-17", "2028-01-26"]
ENTER, LEAVE, YEARLY = 0.3, 0.0, 0.04
CAP = {"SPY": 0.20, "BTC-USD": 0.08}               # their worst days together cost under 5%
PATIENT = (0.5, -0.2, 5)                            # planner 3: buy, sell, days to hold at least


def per_day(m):
    return 24 if m in COINS else 7


def cost(m):
    return 0.002 if m in COINS else 0.0005


def bar_end(m, idx):
    """When an hour is finished. The last fund bar starts at 15:30 New York and lasts 30 minutes."""
    end = idx + pd.Timedelta(hours=1)
    if m in COINS:
        return end
    ny = idx.tz_convert("America/New_York")
    return end.where((ny.hour != 15) | (ny.minute != 30), idx + pd.Timedelta(minutes=30))


def held(raw):
    return raw.replace(0, np.nan).ffill().fillna(0)


def daily_to_bars(daily, idx):
    """A value worked out after day d is known from day d+1 on."""
    if daily.empty:
        return np.zeros(len(idx))
    pos = daily.index.searchsorted(idx.normalize(), side="left") - 1
    return np.where(pos >= 0, daily.to_numpy()[np.maximum(pos, 0)], 0.0)


def time_machine(close, version):
    last = close.groupby(close.index.normalize()).last()
    r = np.log(last).diff()
    vol = r.rolling(20, min_periods=15).std()
    if version == 3:
        week = np.log(last).diff(5)
        link = week.shift(5).rolling(120, min_periods=60).corr(week)
        return (np.sign(week) * np.sign(link)).fillna(0)
    if version == 2:
        move = np.log(last).diff(2) / (vol * 2 ** 0.5)
        return -np.sign(move).where(move.abs() > 1.5, 0).fillna(0)
    feat = pd.concat([r / vol, np.log(last).diff(5) / vol / 5 ** 0.5, np.log(last).diff(20) / vol / 20 ** 0.5], axis=1).to_numpy()
    ahead = (np.log(last).shift(-5) - np.log(last)).to_numpy()
    out = np.zeros(len(last))
    for d in range(len(last)):
        past = np.arange(0, d - 4)                   # their next 5 days must be over
        past = past[~np.isnan(feat[past]).any(axis=1)]
        if len(past) < 60 or np.isnan(feat[d]).any():
            continue
        near = past[np.argsort(((feat[past] - feat[d]) ** 2).sum(axis=1), kind="stable")[:25]]
        x = ahead[near]
        out[d] = np.clip(x.mean() / x.std() * 5 / 2, -1, 1) if x.std() else 0
    return pd.Series(out, last.index)


def votes(bars, seats):
    """{market: frame of votes by hour}. Each hour uses only hours finished by then."""
    trend = {}
    for m, b in bars.items():
        n = per_day(m) * (20 if seats["research"] == 2 else 10)
        s = np.sign(b["close"].diff(n)).fillna(0)
        trend[m] = pd.Series(s.to_numpy(), bar_end(m, b.index))
    out = {}
    for m, b in bars.items():
        n, c = per_day(m), b["close"]
        r = np.log(c).diff()
        v = pd.DataFrame(0.0, b.index, list(VOTERS))
        if k := seats["scanner"]:
            w = n * (10 if k == 2 else 20)
            up, down = c > b["high"].shift().rolling(w).max(), c < b["low"].shift().rolling(w).min()
            v["scanner"] = held(up.astype(float) - down.astype(float))
            if k == 3:
                v["scanner"] = sum(np.sign(c.diff(n * d)).fillna(0) for d in (21, 63)) / 2
        if k := seats["movers"]:
            big = np.sign(r).where(r.abs() > 3 * r.shift().rolling(20 * n).std(), 0).fillna(0)
            v["movers"] = big.replace(0, np.nan).ffill(limit=n - 1).fillna(0) * (1 if k == 1 else -1)
        if k := seats["bigmoney"]:
            if k == 1:
                vol = b["volume"]                    # coin volume from Yahoo is half zeros: no vote there
                x = (vol * np.sign(r)).rolling(5 * n).sum() / vol.rolling(5 * n).sum() if m in FUNDS else 0 * c
            else:
                x = ((2 * c - b["high"] - b["low"]) / (b["high"] - b["low"]).replace(0, np.nan)).fillna(0).rolling(5 * n).mean()
            v["bigmoney"] = np.sign(x).where(x.abs() > 0.05, 0).fillna(0)
        if k := seats["timemachine"]:
            v["timemachine"] = daily_to_bars(time_machine(c, k), b.index)
        if k := seats["analytics"]:
            if k == 1:
                v["analytics"] = np.sign(r.rolling(60 * n).std() - r.rolling(5 * n).std()).fillna(0)
            else:
                smooth = c.diff(10 * n).abs() / c.diff().abs().rolling(10 * n).sum()
                usual = smooth.rolling(60 * n, min_periods=20 * n).median()
                v["analytics"] = np.sign(c.diff(10 * n)).where(smooth > usual, 0).fillna(0)
        if seats["research"]:
            end = bar_end(m, b.index)
            x = sum(trend[o].reindex(end, method="ffill").fillna(0).to_numpy() for o in RELATED[m] if o in trend)
            v["research"] = np.sign(x)
        out[m] = v
    return out


def say(bars, ballots, version):
    """The journal's weight for each voter, by day, from how its past votes did on the day after."""
    if not version:
        return None
    marks = []
    for m, b in bars.items():
        days = b.index.normalize()
        last = b["close"].groupby(days).last()
        r = np.log(last).diff()
        marks.append(ballots[m].groupby(days).last().shift().mul(r / r.rolling(20, min_periods=15).std().shift(), axis=0))
    mark = pd.concat(marks).groupby(level=0).mean().fillna(0)
    w = 60 if version == 1 else 120
    t = mark.rolling(w, min_periods=30).mean() / mark.rolling(w, min_periods=30).std().replace(0, np.nan) * w ** 0.5
    return (1 + t.fillna(0) / 2).clip(0, 2)


def fed_window(idx):
    out = np.zeros(len(idx), bool)
    for d in FED:
        t = pd.Timestamp(d + " 14:00", tz="America/New_York")
        out |= (idx >= t - pd.Timedelta(hours=24)) & (idx < t + pd.Timedelta(hours=1))
    return out


def trade(m, b, score, count, seats, start, always=False, carry=None):
    """One market. Decided when an hour ends, filled at the next opening price. `carry` is the state left by the agents before `start`:
    holding, best close since entry, hour until which entries are blocked, hour of entry."""
    n = per_day(m)
    o, c = b["open"].to_numpy(), b["close"].to_numpy()
    vol = np.log(b["close"]).diff().rolling(20 * n).std().to_numpy() * n ** 0.5      # one normal day
    fed = fed_window(bar_end(m, b.index))
    if seats["calendar"] == 3 and "hold" in b:       # the news reader's holds, from news.py
        fed = fed | b["hold"].to_numpy()
    first = b.index.searchsorted(start)
    pos, pnl, fills = np.zeros(len(b)), np.zeros(len(b)), []
    order = None
    now, best, blocked, since = state = carry or (0.0, 0.0, -1, first)
    enter, leave, least = PATIENT if seats["planner"] == 3 else (ENTER, LEAVE, 0)
    for i in range(max(first - 1, 0), len(b)):
        if i >= first:
            pnl[i] = now * (o[i] / c[i - 1] - 1) if i else 0.0
            if order is not None:
                pnl[i] -= abs(order[0] - now) * cost(m)
                fills.append((b.index[i], m, order[0] - now, o[i], order[1]))
                now, best, since = order[0], o[i], i
            pnl[i] += now * (c[i] / o[i] - 1)
            pos[i] = now
        state = now, best, blocked, since            # before deciding: a new line-up decides this hour again
        order = None                                 # what the team decides with this hour finished
        if np.isnan(vol[i]) or not vol[i]:
            continue
        s, k = (1.0, 2) if always else (score[i], count[i])
        if s <= leave:
            blocked = -1
        if now:
            best = max(best, c[i])
            stop = {0: 0, 1: 3, 2: 2, 3: 5}[seats["alerts"]] * vol[i]
            if s <= leave and i - since >= least * n:
                order = (0.0, "team score %.2f" % s)
            elif stop and not always and c[i] < best * (1 - stop):
                order, blocked = (0.0, "alerts: stop hit"), i + 5 * n
        elif i >= blocked:
            bar = enter
            if fed[i] and not always:
                bar = {0: enter, 1: 9.0, 2: 0.1, 3: 9.0}[seats["calendar"]]
            if s >= bar and k >= 2:
                size = min(CAP[m], YEARLY / (vol[i] * (365 if m in COINS else 252) ** 0.5)) if seats["planner"] else CAP[m]
                if seats["planner"] == 2:
                    size *= min(1.0, s)
                order = (size, "team score %.2f" % s)
    return pos, pnl, fills, order, state


def run(bars, seats, start, always=False, carry=None):
    """The shared account from `start`: daily returns, fills, open orders, holdings, votes and weights."""
    ballots = votes(bars, seats)
    weight = say(bars, ballots, seats["journal"])
    daily, fills, orders, holding, scores, state = [], [], {}, {}, {}, {}
    for m, b in bars.items():
        v = ballots[m].to_numpy()
        w = np.ones_like(v)
        if weight is not None:
            w = np.column_stack([daily_to_bars(weight[a], b.index) for a in VOTERS])
            w[b.index.normalize() <= weight.index[0]] = 1
        total = (w * (v != 0)).sum(axis=1)
        score = np.divide((w * v).sum(axis=1), total, out=np.zeros(len(v)), where=total > 0)
        count = ((v != 0) & (w > 0)).sum(axis=1)
        pos, pnl, f, order, state[m] = trade(m, b, score, count, seats, start, always, (carry or {}).get(m))
        s = pd.Series(pnl, b.index)[start:]
        daily.append(s.groupby(s.index.normalize()).sum().rename(m))
        fills += f
        if order:
            orders[m] = order
        holding[m], scores[m] = state[m][0], score[-1]
    d = pd.concat(daily, axis=1, sort=True).fillna(0)
    return {"daily": d.sum(axis=1), "by_market": d, "fills": sorted(fills), "orders": orders, "holding": holding, "state": state,
            "scores": scores, "votes": {m: ballots[m].iloc[-1] for m in bars}, "weights": weight}


def stats(r, days=365):
    if len(r) < 2 or not r.std():
        return {"result_pct": 0.0, "sharpe": 0.0, "fall_pct": 0.0, "t": 0.0}
    e = (1 + r).cumprod()
    fall = (1 - e / e.cummax().clip(lower=1)).max()
    t = r.mean() / r.std() * len(r) ** 0.5
    return {"result_pct": round(100 * (e.iloc[-1] - 1), 2), "sharpe": round(t / (len(r) / days) ** 0.5, 2),
            "fall_pct": round(100 * fall, 2), "t": round(t, 2)}


def difference_t(a, b):
    """t of the daily difference a - b."""
    d = (a - b).fillna(0)
    return round(d.mean() / d.std() * len(d) ** 0.5, 2) if len(d) > 1 and d.std() else 0.0
