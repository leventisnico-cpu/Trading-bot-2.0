"""The numbers a quant fund would put next to the team's trade. Changes no entry, exit or record of the team.
The one thing the team uses is the size for the day (Nico, 2026-12-31), written once before the 10:00 look and never changed.

python3 -W ignore quant_desk/report.py /mnt/project-files/

Reads team/ (prices, big-size trades, agents' views) and quant-research/replay-2020-2026/ (past trades).
Writes team/quant.json and its own quant-desk/views.csv and sizes.csv, nothing else.
"""

import csv
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quant_desk import diagnostics
from quant_desk import formulas as f
from quant_desk import kelly

NY = "America/New_York"
SIZE, ACCOUNT, TARGET, FAIL, OUT, MOST = 1.9, 100_000.0, 1000.0, 0.06, 660, 2.0    # as in team/BIG_SIZE.md; MOST: buying power
VOTERS = ("scanner", "movers", "bigmoney", "timemachine", "analytics", "research")
SIZED_FROM = "2027-01-04"                             # first day the forecast sets the size
FIRST_LIVE, RECENT, ENOUGH = "2026-12-31", "2024-01-01", 100
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?period1=1072915200&period2=4102444800&interval=1d"


def fetch(symbol):
    ask = urllib.request.Request(URL.format(symbol), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(ask, timeout=30) as r:
        x = json.load(r)["chart"]["result"][0]
    day = pd.to_datetime(x["timestamp"], unit="s", utc=True).tz_convert(NY).normalize().tz_localize(None)
    d = pd.DataFrame(x["indicators"]["quote"][0], day)
    return d[~d.index.duplicated(keep="last")]


def daily(now=None, b=None):
    """Finished days of SPY since 2004, with the VIX close of the same day. Holes in Yahoo's days are filled from the team's 5-minute bars `b`."""
    now = (now or pd.Timestamp.now("UTC")).tz_convert(NY)
    d = fetch("SPY")[["open", "high", "low", "close", "volume"]]
    if b is not None:                                               # 2026-12-31 came without a close
        g = b.groupby("day")
        own = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"))
        d = d.combine_first(own[(g.size() >= 42) & (g["minute"].min() == 570)])     # whole days only; a short day has 42 bars
    d = d.dropna()
    d["vix"] = fetch("%5EVIX")["close"].reindex(d.index).ffill()
    today = now.normalize().tz_localize(None)
    return d[(d.index < today) | ((d.index == today) & (now.hour * 60 + now.minute >= 980))].dropna()


def forecasts(d):
    """Daily sd forecast for every day in `d` and, last, for the next one. Uses only days before."""
    v = f.day_variance(d.open, d.high, d.low, d.close, d.close.shift())[1:]
    return np.concatenate([[np.nan], np.sqrt(f.har(v, d.vix.iloc[1:]))])


def sizes(sds):
    """Steady-risk size for every forecast, as times the account: 1.9 on a day like the average of the 252 before it."""
    s = pd.Series(sds)
    usual = s.rolling(252).mean().shift()
    return np.array([f.steady_size(SIZE, u, x, MOST) if u > 0 and x > 0 else SIZE for u, x in zip(usual, s)])


def note_size(path, now, size, sd):
    """Writes today's size once, before the 10:00 look. A recorded size never changes. Returns the size in force today."""
    local = now.tz_convert(NY)
    today = str(local.date())
    rows = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    known = {r["day"]: float(r["times_account"]) for r in rows}
    if today not in known and today >= SIZED_FROM and size is not None and local.dayofweek < 5 and local.hour < 10:
        known[today] = round(size, 2)
        rows.append({"day": today, "times_account": f"{size:.2f}", "forecast_pct": round(100 * sd, 3), "written_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")})
        path.parent.mkdir(exist_ok=True)
        with path.open("w", newline="") as h:
            w = csv.DictWriter(h, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    return known.get(today, SIZE)


def bars(folder):
    b = pd.read_csv(folder / "daybars" / "SPY-5m.csv", index_col=0)
    b.index = pd.to_datetime(b.index, utc=True).tz_convert(NY)
    b["day"], b["minute"] = b.index.normalize().tz_localize(None), b.index.hour * 60 + b.index.minute
    return b


def window_scale(b, start, sds, end=OUT):
    """How large the move between two times is, as a part of the day's forecast: root mean square over the stored days.

    Measured on the move itself. Adding up squared 5-minute moves came out 27% too low, because 5-minute moves run on.
    """
    a = b[b["minute"] == start].set_index("day")["open"]
    z = b[b["minute"] == end - 5].set_index("day")["close"]
    x = ((z / a - 1) / sds).dropna()
    return float(np.sqrt((x ** 2).mean()))


def per_dollar(t):
    return t["pnl_usd"].astype(float) / (t["qty"].astype(float) * t["entry"].astype(float))


def past(folder):
    """The rules in force on past prices, and what every tried strategy made since 2024."""
    big = pd.read_csv(folder / "BIG11.csv")
    big["ret"], big["day"] = per_dollar(big), pd.to_datetime(big["opened_utc"].str[:10])
    big = big[big["day"] < FIRST_LIVE]
    tried = []
    for p in sorted(folder.glob("[SWK]*.csv")):
        t = pd.read_csv(p)
        x = f.expected(per_dollar(t[t["opened_utc"] >= RECENT]))
        if x and x["n"] >= 20 and x["se"] > 0:
            tried.append(x)
    return big, tried


def edge(big, live, tried, days):
    """What a trade is worth, how sure that is, what size it argues for, and the chance of a failed attempt in a year."""
    recent = big[big["day"] >= RECENT]
    x = np.concatenate([recent["ret"], live])
    e = f.expected(x)
    mean, se = f.shrink(e["mean"], e["se"], *f.crowd([t["mean"] for t in tried], [t["se"] for t in tried]))
    by_day = (recent["ret"] * recent["times"]).groupby(recent["day"]).sum()
    with_quiet = np.concatenate([by_day, np.zeros(max(0, days - len(by_day)))])
    fail = f.ruin(with_quiet, 1, 252, FAIL)[0]
    race = f.ruin(with_quiet, 1, 252, FAIL, goal=0.10)
    usd = SIZE * ACCOUNT
    needed = f.looks_needed(e["mean"] / x.std(ddof=1)) if e["mean"] > 0 else None
    return {"since": RECENT, "trades": e["n"], "live_trades": len(live), "average_usd": round(usd * e["mean"], 2), "low_usd": round(usd * e["low"], 2), "high_usd": round(usd * e["high"], 2),
            "t": round(e["t"], 2), "after_all_tries_usd": round(usd * mean, 2), "strategies_compared": len(tried), "trades_needed_to_prove": needed,
            "kelly_times_account": round(f.kelly(mean, se, float(x.var(ddof=1))), 2), "kelly_if_average_were_certain": round(f.kelly(e["mean"], 0, float(x.var(ddof=1)), 1, 99), 2),
            "chance_attempt_fails_in_a_year": round(fail, 2), "chance_up_10_before_fail_in_a_year": round(race[1], 2)}


def surface(ret, day, times):
    """Where the team stands on the Kelly growth surface."""
    e = kelly.estimate(ret, day)
    now = times * e["average_loss"]
    return {**e, "risk_now": round(now, 4), "best_f_real_results": round(kelly.real_best(kelly.in_r(ret)), 4), "growth_now": float(kelly.growth(now, e["p"], e["b"])),
            "growth_best": float(kelly.growth(e["best_f"], e["p"], e["b"]))}


def measures(ret, day, calendar, loss):
    """Expected R, Sharpe, Sortino, t, p-value, skew, kurtosis and day-to-day echo, quiet days counted as 0."""
    r = np.asarray(ret, float) / loss
    by_day = pd.Series(r).groupby(pd.to_datetime(pd.Series(day)).to_numpy()).sum()
    by_day = by_day.reindex(by_day.index.union(calendar), fill_value=0.0)
    t, p = diagnostics.luck(r)
    rho, band = diagnostics.echo(by_day)
    return {"expected_r": round(float(r.mean()), 3), "sd_r": round(float(r.std(ddof=1)), 3), "t": round(t, 2), "p_value": round(p, 3), "days": len(by_day),
            **{a: None if v is None else round(v, 2) for a, v in diagnostics.ratios(by_day).items()}, "echo": [round(v, 3) for v in rho], "echo_band": round(band, 3)}


def note_views(path, live, b):
    """Keeps each voter's view at each check, once, and marks earlier ones with the next hour's move."""
    rows = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    t = (pd.Timestamp(live["written"]) - pd.Timedelta(minutes=2)).floor("5min")
    seen = live["markets"]["SPY"]["agents"]
    if b.index[-1] + pd.Timedelta(minutes=5) == t.tz_convert(NY) and t.isoformat() not in {r["at"] for r in rows}:
        sign = {"up": 1, "down": -1}
        rows.append({"at": t.isoformat(), **{a: sign.get(seen[a]["view"], 0) for a in VOTERS}, "next_hour": ""})
    for r in rows:
        if r["next_hour"] == "":
            a = pd.Timestamp(r["at"]).tz_convert(NY)
            z = a + pd.Timedelta(minutes=55)
            if a in b.index and z in b.index and b["day"][a] == b["day"][z]:
                r["next_hour"] = round(b["close"][z] / b["open"][a] - 1, 6)
    if rows:
        path.parent.mkdir(exist_ok=True)
        with path.open("w", newline="") as h:
            w = csv.DictWriter(h, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    return [r for r in rows if r["next_hour"] != ""]


def agents(rows):
    moves = [float(r["next_hour"]) for r in rows]
    out = {"looks": len(rows), "days": len({r["at"][:10] for r in rows}), "enough_at": ENOUGH, "skill": {}}
    for a in VOTERS:
        s = f.skill([float(r[a]) for r in rows], moves)
        out["skill"][a] = {"ic": round(s[0], 3), "t": round(s[1], 2)} if s else None
    if rows:
        out["average_view"] = round(f.agree([float(rows[-1][a]) for a in VOTERS]), 2)
    return out


def main(root, now=None):
    root, now = Path(root), now or pd.Timestamp.now("UTC")
    team, local = root / "team", now.tz_convert(NY)
    b = bars(team)
    closes = b.groupby("day")["close"].last()
    minute = local.hour * 60 + local.minute
    today = local.normalize().tz_localize(None)
    done = closes[closes.index < today] if minute < 980 else closes
    normal = float(done.pct_change().tail(14).std())                # the team's own figure
    try:
        d = daily(now, b)
        sds = forecasts(d)
        # yesterday must be there, or the forecast is for the wrong day
        fresh = d.index[-1] >= done.index[-1]
    except Exception as e:                                          # no internet prices: the team's figure is still right
        print("daily prices not read:", type(e).__name__, e)
        fresh = False
    sd, model = (float(sds[-1]), "HAR with VIX") if fresh else (normal, "14-day (daily prices missing)")
    steady = float(sizes(sds)[-1]) if fresh else SIZE
    force = note_size(root / "quant-desk" / "sizes.csv", now, steady if fresh else None, sd)

    price = float(b["close"].iloc[-1])
    big = json.loads((team / "big" / "live.json").read_text())
    held, equity = big["position"], big["equity"]
    dollars = held["qty"] * price if held else force * equity
    begun = b["day"].iloc[-1] == today and 600 <= minute < OUT
    start = int(b["minute"].iloc[-1]) + 5 if begun else 600
    each_day = pd.Series(sds[:-1], d.index) if fresh else pd.Series(closes.pct_change().std(), closes.index)
    earlier = b[b["day"] < today]
    move = sd * window_scale(earlier, start, each_day) if start < OUT else 0.0
    open_usd = held["qty"] * (price - held["entry"]) * (1 if held["side"] == "long" else -1) if held else 0.0
    end, touch = f.reach((TARGET - open_usd) / dollars, move)
    volume = float(b.groupby("day")["volume"].sum().iloc[-21:-1].mean())
    shares = held["qty"] if held else int(dollars / price)
    cost = f.round_trip(shares, price, volume, sd)

    old, tried = past(root / "quant-research" / "replay-2020-2026")
    path = team / "big" / "daytrades.csv"
    mine = pd.read_csv(path) if path.exists() else pd.DataFrame()
    live = per_dollar(mine).to_numpy() if len(mine) else np.array([])
    days = int((d.index >= RECENT).sum()) if fresh else 752
    varies = fresh and str(local.date()) >= SIZED_FROM
    old["times"] = old["day"].map(pd.Series(sizes(sds)[:-1], d.index)).fillna(SIZE) if varies else SIZE
    worth = edge(old, live, tried, days)
    recent = old[old["day"] >= RECENT]
    live_days = mine["opened_utc"].str[:10].tolist() if len(mine) else []
    k = surface(np.concatenate([recent["ret"], live]), recent["day"].dt.strftime("%Y-%m-%d").tolist() + live_days, force)
    calendar = d.index[d.index >= RECENT] if fresh else pd.bdate_range(RECENT, done.index[-1])
    marks = measures(np.concatenate([recent["ret"], live]), recent["day"].dt.strftime("%Y-%m-%d").tolist() + live_days, calendar, k["average_loss"])
    if fresh:                                                       # past trades in units of their own day's forecast, at today's movement (Hull and White 1998)
        moved = old["ret"] / old["day"].map(each_day) * sd
    else:
        moved = old["ret"] / old["unit"] * sd
    bad, worse = f.tail(moved.dropna())
    thousand = float((moved * force * equity >= TARGET).mean())

    trades = []
    for _, x in mine.iterrows():
        t = pd.Timestamp(x["opened_utc"]).tz_convert(NY)
        at = d.index.searchsorted(t.normalize().tz_localize(None)) if fresh else -1      # the forecast made before that day
        s = float(sds[at]) if at >= 0 else sd
        w = s * window_scale(b, max(600, min(655, t.hour * 60 + t.minute // 5 * 5)), each_day)
        r = float(x["pnl_usd"]) / (float(x["qty"]) * float(x["entry"]))
        trades.append({"opened_utc": x["opened_utc"], "side": x["side"], "pnl_usd": float(x["pnl_usd"]), "day_forecast_pct": round(100 * s, 2),
                       "result_in_expected_moves": round(r / w, 2), "result_r": round(r / k["average_loss"], 2)})
    try:
        crew = agents(note_views(root / "quant-desk" / "views.csv", json.loads((team / "live.json").read_text()), b))
    except (KeyError, ValueError, OSError) as e:
        crew = {"looks": 0, "error": f"{type(e).__name__}: {e}"}

    m = lambda x: f"{'-' if x < 0 else '+'}${abs(x):,.0f}"
    at = lambda x: f"{x // 60}:{x % 60:02d}"
    maybe = ", but the range starts below zero" if k["best_f_range"][0] < 0 else ""
    last = f" Latest trade: {trades[-1]['result_r']:+.1f}R." if trades else ""
    lines = [
        f"Movement: a {100 * sd:.2f}% day expected ({model}); the team's 14-day figure says {100 * normal:.2f}%.",
        f"From {at(start)} to 11:00: about {100 * move:.2f}%, or ${dollars * move:,.0f} either way on ${dollars:,.0f}. {100 * thousand:.0f} in 100 past trades would have made $1,000 on a day like this.",
        f"Bad case: 1 trade in 20 loses ${dollars * bad:,.0f} or more, ${dollars * worse:,.0f} on average when it does. Getting in and out costs about ${cost:,.0f}.",
        f"Edge: {m(worth['average_usd'])} a trade since 2024 on {worth['trades']} trades, range {m(worth['low_usd'])} to {m(worth['high_usd'])} (t {worth['t']}); {m(worth['after_all_tries_usd'])} after counting the {worth['strategies_compared']} strategies tried.",
        f"Size: Kelly says {worth['kelly_times_account']} times the account, in force today is {force:.2f}. Chance an attempt fails at 6% within a year: {100 * worth['chance_attempt_fails_in_a_year']:.0f}%.",
        f"Kelly surface: {100 * k['p']:.0f}% won, break-even {100 * k['break_even_p']:.0f}%, a win is {k['b']:.2f} times a loss. Best risk a trade {100 * k['best_f']:.1f}% by the formula, {100 * k['best_f_real_results']:.1f}% on the real results{maybe}; now {100 * k['risk_now']:.2f}%. Chance the edge is above zero: {100 * k['chance_edge_above_zero']:.0f}%.",
        f"Diagnostics: {marks['expected_r']:+.2f}R expected a trade, give or take {marks['sd_r']:.1f}R; Sharpe {marks['sharpe']:.2f}, Sortino {marks['sortino'] or 0:.2f}, t {marks['t']}, p-value {marks['p_value']:.2f} (below 0.05 would hint at an edge).{last}",
        f"Steady-risk size for this day: {steady:.2f} times the account{'' if varies else ', used from ' + SIZED_FROM}.",
        f"Agents: {crew['looks']} looks scored over {crew.get('days', 0)} days; at least {ENOUGH} needed before the scores mean anything.",
    ]
    out = {"written": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "model": model, "day_move_pct": round(100 * sd, 3), "team_normal_day_pct": round(100 * normal, 3),
           "window": {"from": at(start), "to": "11:00", "move_pct": round(100 * move, 3), "move_usd": round(dollars * move), "chance_end_1000": round(end, 3), "chance_touch_1000": round(touch, 3), "past_trades_at_1000": round(thousand, 3)},
           "position_usd": round(dollars), "holding": bool(held), "loss_1_in_20_usd": round(dollars * bad), "average_of_worst_usd": round(dollars * worse), "cost_usd": round(cost, 2),
           "edge": worth, "kelly_surface": k, "diagnostics": marks, "size": {"in_force": force, "steady_from": SIZED_FROM, "kelly": worth["kelly_times_account"], "steady_risk": round(steady, 2)}, "agents": crew, "trades": trades, "lines": lines}
    (team / "quant.json").write_text(json.dumps(out, indent=1))
    print("\n".join("QUANT " + x for x in lines))
    return out


if __name__ == "__main__":
    main(sys.argv[1])
