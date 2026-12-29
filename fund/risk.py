"""The risk office: one view of risk over all practice bots, and the shared account. See RULES.md.

python3 fund/risk.py PROJECT_FILES_DIR [--dry]

Reads the bots' records, never changes them. Writes only to PROJECT_FILES_DIR/fund/.
"""

import csv
import datetime as dt
import importlib.util
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

RESEARCH = Path(__file__).resolve().parents[1] / "research"
START, EQUITY = "2026-12-30", 100_000.0
SHARES = {"crypto": 1 / 2, "credit": 1 / 3, "futures": 1 / 5}
FOLDERS = {"crypto": "crypto-trend", "credit": "credit-warning", "futures": "quant-paper"}
STALE_DAYS = {"crypto": 5, "credit": 6, "futures": 10}     # the same as boss/review.py
FUTURES_CAPITAL = 1_000_000
LIMITS = {"yearly_movement": 0.06, "worst_day": 0.03, "worst_crash": 0.05, "all_groups_at_once": 0.07}
HALF_AT, FULL_AGAIN, OFF_AT = 0.04, 0.02, 0.07
DIAL_COST = 0.001
MAX_MOVE, CRYPTO_CRASH = 0.25, -0.40
CRASHES = {"2008 bank crisis": ("2008-09-12", "2008-10-10"), "2010 flash crash": ("2010-05-03", "2010-05-20"),
           "2011 US downgrade": ("2011-07-22", "2011-08-08"), "2015 China": ("2015-08-17", "2015-08-25"),
           "2018 volatility": ("2018-01-26", "2018-02-08"), "2020 pandemic": ("2020-02-19", "2020-03-23"),
           "2022 inflation": ("2022-04-04", "2022-05-12"), "2024 yen": ("2024-07-31", "2024-08-05"),
           "2025 tariffs": ("2025-04-02", "2025-04-08")}
# futures market: (price series, dollars per 1.0 of price, group). Same contracts as quant_paper/markets.py
FUTURES = {
    "SP500": ("ES=F", 5, "stocks"), "NASDAQ": ("NQ=F", 2, "stocks"), "US5": ("ZF=F", 1000, "bonds"),
    "US10": ("ZN=F", 1000, "bonds"), "US20": ("ZB=F", 1000, "bonds"), "EUR": ("6E=F", 125_000, "currencies"),
    "GBP": ("6B=F", 62_500, "currencies"), "JPY": ("6J=F", 12_500_000, "currencies"),
    "AUD": ("6A=F", 100_000, "currencies"), "CAD": ("6C=F", 100_000, "currencies"),
    "CHF": ("6S=F", 125_000, "currencies"), "MXP": ("6M=F", 500_000, "currencies"), "GOLD": ("GC=F", 10, "metals"),
    "SILVER": ("SI=F", 1000, "metals"), "COPPER": ("HG=F", 25_000, "metals"), "CRUDE": ("CL=F", 500, "energy"),
    "GAS": ("NG=F", 10_000, "energy"), "HEATOIL": ("HO=F", 42_000, "energy"), "CORN": ("ZC=F", 50, "farm"),
    "SOYBEAN": ("ZS=F", 50, "farm"), "WHEAT": ("ZW=F", 50, "farm"), "CATTLE": ("LE=F", 400, "farm"),
    "SUGAR": ("SB=F", 1120, "farm"),
}
GROUPS = {v[0]: v[2] for v in FUTURES.values()} | {"SPY": "stocks", "BTC-USD": "crypto", "ETH-USD": "crypto"}
DECISION_FIELDS = ["decided", "dial", "limit_dial", "brake", "fall_pct", "binding", "gross", "stale"]


# ---------- records ----------

def read(path):
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def curves(root):
    """Each bot's result as a growth curve starting at 1, one value per recorded day."""
    out = {}
    for bot, folder in FOLDERS.items():
        days = read(root / folder / "days.csv")
        if bot == "futures":
            values = [1 + float(d["profit"]) / FUTURES_CAPITAL for d in days]
        else:
            values = [float(d["equity"]) / EQUITY for d in days]
        out[bot] = pd.Series(values, pd.to_datetime([d["day"] for d in days]), dtype=float)
    return out


def stopped(root):
    """Bots that reached their own loss limit and hold nothing."""
    out = set()
    for bot in ("crypto", "credit"):
        days = read(root / FOLDERS[bot] / "days.csv")
        if days and float(days[-1]["fall_from_peak_pct"]) >= 10:
            out.add(bot)
    state = futures_state(root)
    if state and state["stopped"]:
        out.add("futures")
    return out


def futures_state(root):
    path = root / FOLDERS["futures"] / "state.json"
    return json.loads(path.read_text()) if path.exists() else None


def futures_weights(root):
    """Position values as a share of the futures bot's account."""
    state = futures_state(root)
    held = state["positions"] if state else {}
    return {FUTURES[k][0]: p["n"] * p["mark"] * FUTURES[k][1] / FUTURES_CAPITAL for k, p in held.items()}


# ---------- risk ----------

def moves(closes):
    """Daily percent moves on weekdays; weekend crypto moves land on Monday."""
    days = pd.bdate_range(min(s.index[0] for s in closes.values()), max(s.index[-1] for s in closes.values()))
    table = {}
    for name, s in closes.items():
        filled = s.reindex(days.union(s.index)).ffill(limit=5).reindex(days)
        table[name] = filled.pct_change(fill_method=None).clip(-MAX_MOVE, MAX_MOVE)
    return pd.DataFrame(table)


def shared_weights(weights, off=()):
    """Holdings of the shared account at full dial: bot by market."""
    return {b: {m: SHARES[b] * w for m, w in weights[b].items() if w} if b not in off else {} for b in SHARES}


def measure(shared, move):
    """The four limit measures and the overlap between bots, at full dial. Losses are positive."""
    net = pd.DataFrame(shared).fillna(0.0).sum(axis=1)
    if not len(net) or not net.abs().sum():
        return {"measures": dict.fromkeys(LIMITS, 0.0), "worst_day_on": None, "crashes": {}, "groups": {}, "bots": {},
                "overlap": {}}
    x = move[net.index]
    missing = [m for m in net.index if x[m].iloc[-60:].isna().any() and x[m].iloc[-60:].notna().sum() < 40]
    if missing:
        raise SystemExit("STOPPED: too few recent prices for " + ", ".join(missing))
    pnl = x.fillna(0) @ net
    year = pnl.iloc[-252:]
    vol = max(year.std(), pnl.iloc[-60:].std()) * 252 ** 0.5
    crashes = {}
    for name, (a, b) in CRASHES.items():
        part = move.loc[pd.Timestamp(a) + pd.offsets.BDay(1):b]
        if not len(part):
            continue
        change = {m: (1 + part[m].fillna(0)).prod() - 1 if part[m].notna().any()
                  else (CRYPTO_CRASH if GROUPS[m] == "crypto" else 0.0) for m in net.index}
        crashes[name] = float(sum(net[m] * change[m] for m in net.index))
    group = pd.Series({m: GROUPS[m] for m in net.index})
    by_group = {}
    for g in sorted(group.unique()):
        own = net[group == g]
        five = (x[own.index].fillna(0) @ own).rolling(5).sum()
        by_group[g] = {"net_pct": round(100 * own.sum(), 2), "worst_five_days_pct": round(-100 * min(five.min(), 0), 2)}
    bots = pd.DataFrame({b: x[list(w)].fillna(0) @ pd.Series(w) for b, w in shared.items() if w})
    recent = bots.iloc[-252:]
    corr, var = recent.corr(), year.var()
    return {
        "measures": {"yearly_movement": float(vol), "worst_day": float(max(-pnl.min(), 0)),
                     "worst_crash": max(0.0, -min(crashes.values(), default=0.0)),
                     "all_groups_at_once": sum(g["worst_five_days_pct"] for g in by_group.values()) / 100},
        "worst_day_on": str(pnl.idxmin().date()),
        "crashes": crashes, "groups": by_group,
        "bots": {b: {"yearly_movement_pct": round(100 * recent[b].std() * 252 ** 0.5, 2),
                     "share_of_risk_pct": round(100 * recent[b].cov(year) / var, 1) if var else 0.0} for b in bots},
        "overlap": {f"{a} and {b}": round(float(corr.loc[a, b]), 2)
                    for i, a in enumerate(corr) for b in list(corr)[i + 1:]},
    }


def limit_dial(measures):
    """Largest size that fits every limit, and the limit that decides it."""
    size = {k: LIMITS[k] / v if v > LIMITS[k] else 1.0 for k, v in measures.items()}
    tightest = min(size, key=size.get)
    return size[tightest], tightest if size[tightest] < 1 else ""


def brake(fall, before):
    """Brake on the fall from the peak. Off stays off."""
    if before == 0 or fall >= OFF_AT:
        return 0.0
    if fall >= HALF_AT:
        return 0.5
    return 1.0 if fall <= FULL_AGAIN else before


def decide(measures, fall, last, stale):
    """The dial from the next weekday on. `last` is the newest decision or None."""
    limit, binding = limit_dial(measures)
    b = brake(fall, float(last["brake"]) if last else 1.0)
    dial = np.floor(min(limit, b) * 10 + 1e-9) / 10
    if stale and last:
        dial = min(dial, float(last["dial"]))
    return {"dial": float(dial), "limit_dial": round(limit, 3), "brake": b, "fall_pct": round(100 * fall, 2),
            "binding": "brake" if b < limit else binding, "stale": " ".join(stale)}


# ---------- shared account ----------

def account(curve, decisions, futures_w, move, off=()):
    """The shared account by weekday since START, only for days every daily bot has finished."""
    first = pd.Timestamp(START)
    daily = [curve[b] for b in ("crypto", "credit") if b not in off] or [curve["futures"]]
    if not decisions or any(s.empty for s in daily):
        return []
    end = min(s.index[-1] for s in daily)
    days = pd.bdate_range(first, end)
    known = curve["futures"]
    grid = pd.DatetimeIndex([first - pd.offsets.BDay(1)]).append(days)
    ret, estimated = {}, []
    for b, s in curve.items():
        on = pd.concat([pd.Series({pd.Timestamp("2000-01-01"): 1.0}), s]).reindex(grid, method="ffill")
        # the futures account does not reinvest: its results are shares of the starting account
        ret[b] = (on.diff() if b == "futures" else on.pct_change()).iloc[1:]
    for d in days:
        if "futures" not in off and (known.empty or d > known.index[-1]):
            row = move.loc[d] if d in move.index else pd.Series(dtype=float)
            ret["futures"][d] = sum(w * np.nan_to_num(row.get(m, 0.0)) for m, w in futures_w.items())
            estimated.append(d)
    rows, equity, fixed, peak, dial = [], EQUITY, EQUITY, EQUITY, None
    for d in days:
        due = [x for x in decisions if pd.Timestamp(x["decided"]) < d]
        new = float(due[-1]["dial"]) if due else 0.0
        cost = DIAL_COST * float(due[-1]["gross"]) * abs(new - dial) if due and dial is not None else 0.0
        dial = new
        part = {b: dial * SHARES[b] * ret[b][d] for b in SHARES}
        equity *= 1 + sum(part.values()) - cost
        fixed *= 1 + sum(SHARES[b] * ret[b][d] for b in SHARES)
        peak = max(peak, equity)
        rows.append({"day": str(d.date()), "equity": round(equity, 2), "fixed_equity": round(fixed, 2), "dial": dial}
                    | {b + "_pct": round(100 * v, 4) for b, v in part.items()}
                    | {"cost_pct": round(100 * cost, 4), "fall_from_peak_pct": round(100 * (1 - equity / peak), 2),
                       "estimated": "yes" if d in estimated else ""})
    return rows


def write(path, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


# ---------- the daily run ----------

def load(name, *path):
    sys.path.insert(0, str(RESEARCH / "new_markets"))
    spec = importlib.util.spec_from_file_location(name, RESEARCH.joinpath(*path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def last_close(now):
    """The newest date whose New York session is over."""
    return str((now if now.hour >= 17 else now - dt.timedelta(days=1)).date())


def market_data(root, now):
    """What each bot will hold next, and the price history of those markets."""
    lessons = load("fund_lessons", "lessons", "run.py")
    markets = load("fund_markets", "new_markets", "run.py")
    utc_day = str((now.astimezone(dt.timezone.utc) - dt.timedelta(days=1)).date())
    _, signal, base = markets.crypto(utc_day)
    _, goal, _ = lessons.credit(last_close(now))
    weights = {"crypto": (signal * base).iloc[-1].fillna(0).to_dict(), "credit": goal.iloc[-1].fillna(0).to_dict(),
               "futures": futures_weights(root)}
    names = sorted({m for w in weights.values() for m in w})
    with ThreadPoolExecutor(4) as pool:
        closes = dict(zip(names, pool.map(lambda s: markets.prices(s, last_close(now)).close, names)))
    return weights, moves(closes), {m: str(s.index[-1].date()) for m, s in closes.items()}


def stale_records(curve, today, off, price_days):
    out = [b for b, s in curve.items() if b not in off
           and (today - (s.index[-1].date() if len(s) else dt.date.fromisoformat(START))).days > STALE_DAYS[b]]
    if price_days and (today - dt.date.fromisoformat(min(price_days.values()))).days > 5:
        out.append("prices")
    return out


def run(root, now, data, dry=False):
    weights, move, price_days = data
    folder = root / "fund"
    curve, off, today = curves(root), stopped(root), now.date()
    shared = shared_weights(weights, off)
    risk = measure(shared, move)
    gross = sum(abs(w) for b in shared.values() for w in b.values())
    decisions = read(folder / "decisions.csv")
    days = account(curve, decisions, weights["futures"], move, off)
    fall = days[-1]["fall_from_peak_pct"] / 100 if days else 0.0
    if any(d["decided"] == str(today) for d in decisions):
        new, choice = False, decisions[-1]
    else:
        new = True
        choice = {"decided": str(today), "gross": round(gross, 4)} | decide(risk["measures"], fall, decisions[-1] if decisions else None,
                                                                         stale_records(curve, today, off, price_days))
    report = {"written": now.isoformat(timespec="minutes"), "decision": choice, "account": days[-1] if days else None,
              "limits_pct": {k: 100 * v for k, v in LIMITS.items()},
              "measures_pct": {k: round(100 * v, 2) for k, v in risk["measures"].items()},
              "crashes_pct": {k: round(100 * v, 2) for k, v in risk["crashes"].items()},
              "worst_day_on": risk["worst_day_on"], "groups": risk["groups"], "bots": risk["bots"], "overlap": risk["overlap"],
              "holdings_pct": {b: {m: round(100 * w, 2) for m, w in v.items()} for b, v in shared.items()},
              "stopped_bots": sorted(off)}
    if not dry:
        folder.mkdir(parents=True, exist_ok=True)
        if new:
            fresh = not decisions
            with (folder / "decisions.csv").open("a", newline="") as f:
                w = csv.DictWriter(f, DECISION_FIELDS)
                if fresh:
                    w.writeheader()
                w.writerow(choice)
        if days:
            write(folder / "days.csv", days)
        (folder / "report.json").write_text(json.dumps(report, indent=1))
    return report


def text(r):
    d, a = r["decision"], r["account"]
    lines = [f"Shared account: ${a['equity']:,.2f} on {a['day']}, fall {a['fall_from_peak_pct']}%, "
             f"dial fixed at 1: ${a['fixed_equity']:,.2f}" if a else f"Shared account: first day is {START}",
             f"Dial decided {d['decided']}: {d['dial']} (held down by: {d['binding'] or 'nothing'})"]
    lines += [f"  {k:20} {v:6.2f}%  limit {r['limits_pct'][k]:.0f}%" for k, v in r["measures_pct"].items()]
    for part in ("bots", "groups", "overlap", "crashes_pct", "holdings_pct"):
        lines.append(part + ": " + json.dumps(r[part]))
    if d["stale"]:
        lines.append("CHECK: too old: " + d["stale"])
    if r["stopped_bots"]:
        lines.append("CHECK: stopped at their own limit: " + ", ".join(r["stopped_bots"]))
    if float(d["brake"]) < 1:
        lines.append("BRAKE ON: " + ("everything off, needs Nico" if float(d["brake"]) == 0 else "half size"))
    return "\n".join(lines)


def main(args):
    root, now = Path(args[0]), dt.datetime.now(ZoneInfo("America/New_York"))
    print(text(run(root, now, market_data(root, now), "--dry" in args)))


if __name__ == "__main__":
    main(sys.argv[1:])
