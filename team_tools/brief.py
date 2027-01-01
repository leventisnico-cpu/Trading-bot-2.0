"""The quant-strategies bots as tools of the ten-agent team: one brief before the open. Called by run.sh.

Each tool belongs to one agent. They inform; none adds, blocks or resizes a trade.
Writes team/tools/brief.json (latest), briefs/DAY.txt (full output) and leans.csv: what each tool leans to, written before
9:30 and never changed, with SPY's move from 10:00 to 11:00 filled in afterwards. That record is how a tool earns a vote.
"""

import contextlib
import csv
import importlib.util
import io
import json
import os
import sys
import threading
import time
from pathlib import Path

import pandas as pd

NY = "America/New_York"
FIELDS = ["day", "tool", "agent", "lean", "reading", "written_utc", "spy_10_to_11_pct"]
ENOUGH = 100
OWNER = {"vix-term-structure": "timemachine", "macro-regime": "research", "cftc-hedge-fund-positioning": "bigmoney", "short-volume": "movers",
         "options-positioning": "bigmoney", "earnings-calendar-drift": "calendar", "factor-monitor": "scanner", "goldman-risk-report": "alerts",
         "sec-13f-tracker": "bigmoney", "insider-buys": "bigmoney"}


def yahoo(symbol, name=None):
    """Daily closes of finished days."""
    import requests
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    r = requests.get(url, params={"range": "5y", "interval": "1d"}, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    x = r.json()["chart"]["result"][0]
    at = pd.to_datetime(x["timestamp"], unit="s", utc=True).tz_convert(NY)
    s = pd.Series(x["indicators"]["quote"][0]["close"], at.normalize().tz_localize(None), name=name or symbol, dtype=float).dropna()
    now = pd.Timestamp.now(NY)
    return s[~s.index.duplicated(keep="last")][lambda s: (s.index < now.normalize().tz_localize(None)) | (now.hour >= 17)]


# --- what each reading leans to, written down 2027-01-01 before any record. Changing one starts its count again. ---


def lean_vix(ratio):
    return "down" if ratio > 1 else "up" if ratio < 0.9 else "none"


def lean_macro(reds):
    return "up" if reds <= 1 else "down" if reds >= 4 else "none"


def lean_cftc(percentile):
    return "up" if percentile >= 90 else "down" if percentile <= 10 else "none"


def lean_short(z):
    return "down" if z >= 2 else "up" if z <= -2 else "none"


def bot(repo, name):
    sys.path[:0] = [p for p in (str(repo / "bots"), str(repo / "strategies")) if p not in sys.path]
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), repo / "bots" / name / "bot.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    if name == "vix-term-structure":                        # Cboe refuses scripts, Yahoo has the same closes
        m.load = lambda index: yahoo("%5E" + index, index).rename_axis("DATE")
    if name == "macro-regime":                              # the repository's own other loader, which the Fed site accepts
        from _lib import data
        m.fetch = data.fred
    return m


def run_bot(repo, name):
    """(table the bot made, what it printed)"""
    m, kept, said = bot(repo, name), {}, io.StringIO()
    m.write_out = lambda slug, df=None, obj=None: kept.update(df=df)
    old = sys.argv
    sys.argv = [name]
    try:
        with contextlib.redirect_stdout(said):
            m.main()
    finally:
        sys.argv = old
    if kept.get("df") is None:
        raise RuntimeError("no table")
    return kept["df"], said.getvalue()


def risk():
    """goldman-risk-report: Goldman's gs-quant functions on SPY, no login."""
    import gs_quant.timeseries as ts
    s = yahoo("SPY")
    v = ts.volatility(s, 22)
    z = (v.iloc[-1] - v.tail(252).mean()) / v.tail(252).std()
    rsi = ts.relative_strength_index(s, 14).iloc[-1]
    flags = [x for x, on in ((f"movement {z:.1f} spreads above its year", z > 2), (f"RSI {rsi:.0f}", rsi > 70 or rsi < 30)) if on]
    text = f"SPY moved at {v.iloc[-1]:.0f}% a year over 22 days, RSI {rsi:.0f}. Flags: {', '.join(flags) or 'none'}"
    return text, "none", text


def tell(name, d):
    """(one plain line, lean) from a bot's table"""
    if name == "vix-term-structure":
        x = d.iloc[-1]
        k = x["VIX/3M"]
        return f"VIX {x.VIX:.1f}, 9-day {x.VIX9D:.1f}, 3-month {x.VIX3M:.1f} ({x.date.date()}): {'near-term fear is highest' if k > 1 else 'calm curve' if k < 0.9 else 'in between'}", lean_vix(k)
    if name == "macro-regime":
        reds = int(d.red_flags.iloc[0])
        return f"Economy: {reds} of 7 warning signs on, {d.regime.iloc[0].split(' (')[0].lower()}", lean_macro(reds)
    if name == "cftc-hedge-fund-positioning":
        x = d[d.market == "E-mini S&P 500"].iloc[0]
        return f"Hedge funds are net {x.net:+,} S&P 500 futures ({x.report_date}), higher than {x.pctile_3y:.0f}% of the last 3 years, {x.net_wk_chg:+,} in a week", lean_cftc(x.pctile_3y)
    if name == "short-volume":
        x = d[d.ticker == "SPY"].iloc[0]
        return f"Short sales were {x.ratio_today:.0f}% of SPY's volume at FINRA, usually {x.avg_ratio:.0f}%", lean_short(x.zscore)
    if name == "options-positioning":
        x = d[d.symbol == "SPY"].iloc[0]
        return f"SPY options: {x.pc_oi:.2f} puts for each call held, puts {x.skew_pts:+.1f} points dearer than calls", "none"
    if name == "earnings-calendar-drift":
        near = d[d.days_to.between(0, 7)]
        return "Big companies reporting within 7 days: " + (", ".join(f"{t} {n}" for t, n in zip(near.ticker, near.next_date)) or "none"), "none"
    if name == "factor-monitor":
        x = d.sort_values("ret_3m")
        return f"Best stock style over 3 months: {x.factor.iloc[-1]} {x.ret_3m.iloc[-1]:+.1f}%, worst: {x.factor.iloc[0]} {x.ret_3m.iloc[0]:+.1f}% (the data run about two months late)", "none"
    if name == "sec-13f-tracker":
        g = d[d.trade > 1e6].groupby("name").fund.nunique().sort_values(ascending=False).head(3)
        return "Most funds added last quarter: " + ", ".join(f"{k.title()} ({v})" for k, v in g.items()), "none"
    g = d.groupby("ticker").dollars.sum().sort_values(ascending=False).head(3) if len(d) else {}
    return "Biggest insider buys: " + (", ".join(f"{k} ${v / 1e6:.1f}M" for k, v in g.items()) or "none"), "none"


def outcome(bars, day):
    """SPY's move from 10:00 to 11:00 in percent, or None when the prices are not there"""
    d = bars[bars.day == day]
    a, z = d[d.clock == "10:00"].open, d[d.clock == "10:55"].close
    return round(100 * (z.iloc[0] / a.iloc[0] - 1), 3) if len(a) and len(z) else None


def read_bars(root):
    b = pd.read_csv(root / "team" / "daybars" / "SPY-5m.csv", index_col=0)
    t = pd.to_datetime(b.index, utc=True).tz_convert(NY)
    return b.assign(day=t.strftime("%Y-%m-%d"), clock=t.strftime("%H:%M"))


def note(path, tools, now, bars):
    """Adds today's leans once, before 9:30 on a weekday, and fills in what SPY did on past days."""
    local = now.tz_convert(NY)
    day = str(local.date())
    rows = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    for r in rows:
        if not r["spy_10_to_11_pct"] and r["day"] < day:
            x = outcome(bars, r["day"])
            r["spy_10_to_11_pct"] = "" if x is None else x
    if local.dayofweek < 5 and (local.hour, local.minute) < (9, 30):
        have = {(r["day"], r["tool"]) for r in rows}
        rows += [dict(day=day, tool=t["tool"], agent=t["agent"], lean=t["lean"], reading=t["says"], written_utc=now.strftime("%Y-%m-%dT%H:%M:%SZ"), spy_10_to_11_pct="")
                 for t in tools if t["ok"] and (day, t["tool"]) not in have]
    with path.open("w", newline="") as h:
        w = csv.DictWriter(h, FIELDS)
        w.writeheader()
        w.writerows(rows)
    return rows


def score(rows):
    """Per tool: days it leaned up or down and was settled, and how often SPY went that way."""
    out = {}
    for r in rows:
        if r["lean"] in ("up", "down") and r["spy_10_to_11_pct"] not in ("", None):
            x = float(r["spy_10_to_11_pct"]) * (1 if r["lean"] == "up" else -1)
            out.setdefault(r["tool"], []).append(x)
    return {k: {"days": len(v), "right_pct": round(100 * sum(x > 0 for x in v) / len(v)), "average_pct": round(sum(v) / len(v), 3), "enough_at": ENOUGH} for k, v in out.items()}


def use(repo, name):
    """One tool's entry for the brief, and its full text. One broken source must not stop the others."""
    t = {"tool": name, "agent": OWNER[name], "ok": True, "lean": "none"}
    try:
        if name in ("sec-13f-tracker", "insider-buys") and not os.environ.get("SEC_USER_AGENT"):
            raise RuntimeError("off: the SEC wants a contact address in SEC_USER_AGENT")
        if name == "goldman-risk-report":
            t["says"], t["lean"], text = risk()
        else:
            d, text = run_bot(repo, name)
            t["says"], t["lean"] = tell(name, d)
    except (Exception, SystemExit) as e:
        t.update(ok=False, lean="none", says=str(e)[:160] or type(e).__name__)
        text = t["says"]
    return t, text


def main(root, repo):
    now = pd.Timestamp.now("UTC")
    out = root / "team" / "tools"
    (out / "briefs").mkdir(parents=True, exist_ok=True)
    tools, texts = {}, {}
    for again in (False, True):                             # a second try at the end: Yahoo's options sometimes refuse the first
        todo = [n for n in OWNER if n not in tools or (not tools[n]["ok"] and not tools[n]["says"].startswith("off:"))]
        if again and todo:
            time.sleep(30)
        for name in todo:
            tools[name], texts[name] = use(repo, name)
    for t in tools.values():
        print(f"TOOL {'ok ' if t['ok'] else 'OFF'} {t['agent']:12s} {t['tool']:28s} {t['lean']:5s} {t['says']}")
    tools, full = list(tools.values()), [f"##### {n}, for {OWNER[n]}\n{x}\n" for n, x in texts.items()]
    rows = note(out / "leans.csv", tools, now, read_bars(root))
    (out / "briefs" / f"{now.tz_convert(NY).date()}.txt").write_text("\n".join(full))
    (out / "brief.json").write_text(json.dumps({"written": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "use": "Information for the agents. Never adds, blocks or resizes a trade.",
                                                "tools": tools, "score": score(rows)}, indent=1))


if __name__ == "__main__":
    threading.Timer(400, lambda: os._exit(1)).start()       # never hang a scheduled run
    main(Path(sys.argv[1]), Path(sys.argv[2]))
    sys.stdout.flush()
    os._exit(0)
