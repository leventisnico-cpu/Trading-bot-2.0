"""Trades Bitcoin and Ether trends on Kraken. Practice money unless told otherwise.

python3 kraken_bot/bot.py practice   FOLDER   trade practice money at Kraken's live prices
python3 kraken_bot/bot.py check               test the API key; sends one order marked "validate only"
python3 kraken_bot/bot.py start-live FOLDER MONEY   give the bot this much of the account, once
python3 kraken_bot/bot.py live       FOLDER   trade that money

Run once a day after 00:00 UTC. Running again the same day does nothing more.
See README.md. The rules come from research/kraken/RULES.md, idea D.
"""

import base64
import csv
import datetime as dt
import hashlib
import hmac
import json
import math
import os
import secrets
import statistics
import sys
import time
import urllib.parse
import urllib.request
from decimal import ROUND_DOWN, ROUND_UP, Decimal
from pathlib import Path

API = "https://api.kraken.com"
QUOTE = "CAD"
COINS = {"BTC": "XBT", "ETH": "ETH"}            # our name: Kraken's name
CHANNELS = (5, 10, 20, 30, 60, 90, 150, 250, 360)
SWING = 0.04                                    # yearly volatility aimed for, per coin
MOST = 0.5                                      # of the money, in one coin
DRIFT = 0.2                                     # leave a holding alone until it is this far off
STOP_AT = 0.10                                  # fall from the peak that ends it until a person restarts it
TAKER = 0.0080                                  # Kraken Pro's first tier, used for practice fills
PATIENCE = 300                                  # seconds an order waits at the cheaper fee
REACH = Decimal("0.005")                        # then how far past the price it may go
PRACTICE_MONEY = 10_000.0
NEEDED = {"query-funds", "query-open-trades", "query-closed-trades", "modify-trades", "close-trades"}
ALLOWED = NEEDED | {"query-ledger"}
DONE = ("closed", "canceled", "expired")


class Stop(Exception):
    """Something is not as expected, so nothing more is traded in this run."""


# ------------------------------------------------------------------ Kraken

def sign(path, body, nonce, secret):
    inner = hashlib.sha256((str(nonce) + body).encode()).digest()
    return base64.b64encode(hmac.new(base64.b64decode(secret), path.encode() + inner, hashlib.sha512).digest()).decode()


class Kraken:
    def __init__(self, key="", secret=""):
        self.key, self.secret, self.nonce = key, secret, 0

    def _send(self, request):
        with urllib.request.urlopen(request, timeout=30) as r:
            got = json.load(r)
        if got.get("error"):
            raise Stop("Kraken said: " + "; ".join(got["error"]))
        return got["result"]

    def public(self, name, **args):
        url = "%s/0/public/%s?%s" % (API, name, urllib.parse.urlencode(args))
        return self._send(urllib.request.Request(url, headers={"User-Agent": "trend-bot"}))

    def private(self, name, **args):
        if not (self.key and self.secret):
            raise Stop("KRAKEN_API_KEY and KRAKEN_API_SECRET are not set")
        self.nonce = max(self.nonce + 1, time.time_ns() // 1000)
        path, body = "/0/private/" + name, urllib.parse.urlencode({"nonce": self.nonce, **args})
        return self._send(urllib.request.Request(API + path, body.encode(), {
            "API-Key": self.key, "API-Sign": sign(path, body, self.nonce, self.secret), "User-Agent": "trend-bot"}))

    def market(self, coin):
        """Order rules and best prices for the pair we trade."""
        (name, rules), = self.public("AssetPairs", pair=COINS[coin] + QUOTE).items()
        (_, tick), = self.public("Ticker", pair=COINS[coin] + QUOTE).items()
        bid, ask = Decimal(tick["b"][0]), Decimal(tick["a"][0])
        if not 0 < bid <= ask or ask / bid > Decimal("1.02"):
            raise Stop("%s prices look wrong: %s and %s" % (coin, bid, ask))
        return {"pair": name, "base": rules["base"], "quote": rules["quote"], "status": rules["status"],
                "tick": Decimal(rules["tick_size"]), "lot": Decimal(1).scaleb(-int(rules["lot_decimals"])),
                "least": Decimal(rules["ordermin"]), "least_cost": Decimal(rules["costmin"]), "bid": bid, "ask": ask}

    def closes(self, coin, today):
        """Finished daily closes in US dollars, the most traded market."""
        got = self.public("OHLC", pair=COINS[coin] + "USD", interval=1440)
        (bars,) = [v for k, v in got.items() if k != "last"]
        midnight = int(dt.datetime(today.year, today.month, today.day, tzinfo=dt.timezone.utc).timestamp())
        bars = [b for b in bars if b[0] < midnight]
        times, close = [b[0] for b in bars], [float(b[4]) for b in bars]
        if len(bars) < 2 * max(CHANNELS) - 10 or times[-1] != midnight - 86400:
            raise Stop("%s daily prices are missing or late" % coin)
        if any(b - a != 86400 for a, b in zip(times, times[1:])):
            raise Stop("%s daily prices have a gap" % coin)
        if any(not c > 0 for c in close) or any(not 0.5 < b / a < 2 for a, b in zip(close, close[1:])):
            raise Stop("%s daily prices hold an impossible move" % coin)
        return close


# ------------------------------------------------------------------- rules

def channel(close, n):
    """True while long. In at a new n-day high, out below the highest channel middle seen since."""
    held, stop = False, 0.0
    for i in range(n - 1, len(close)):
        window = close[i - n + 1:i + 1]
        high, mid = max(window), (max(window) + min(window)) / 2
        if held:
            stop = max(stop, mid)
            held = close[i] > stop
        elif close[i] >= high:
            held, stop = True, mid
    return held


def target(close):
    """Share of the money to hold in this coin."""
    signal = sum(channel(close, n) for n in CHANNELS) / len(CHANNELS)
    last = close[-61:]
    swing = statistics.stdev(b / a - 1 for a, b in zip(last, last[1:])) * math.sqrt(365)
    return signal * min(MOST, SWING / swing) if swing else 0.0


# ------------------------------------------------------------------- books

def save(path, state):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w") as f:
        json.dump(state, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def new_state(money):
    return {"cash": money, "coins": dict.fromkeys(COINS, 0.0), "start": money, "peak": money,
            "halted": False, "last_day": "", "pending": None}


def book(state, coin, side, filled, cost, fee):
    way = 1 if side == "buy" else -1
    state["coins"][coin] = max(0.0, state["coins"][coin] + way * filled)
    state["cash"] -= way * cost + fee


def down(x, step):
    return (x / step).to_integral_value(ROUND_DOWN) * step


def big_enough(m, size):
    return size >= m["least"] and size * m["bid"] >= m["least_cost"]


# ----------------------------------------------------------------- brokers

class Practice:
    """Fills everything at once at the worse price and the higher fee."""

    def __init__(self, kraken, state, path):
        self.state, self.path = state, path

    def begin(self, markets):
        pass

    def trade(self, coin, side, size, m):
        cost = float(size * (m["ask"] if side == "buy" else m["bid"]))
        book(self.state, coin, side, float(size), cost, cost * TAKER)
        save(self.path, self.state)


class Live:
    """Waits at the cheaper fee, then takes the price on offer. Every order is written down before
    it is sent, so a crash or a lost reply is looked up on Kraken and never sent twice."""

    def __init__(self, kraken, state, path):
        self.k, self.state, self.path = kraken, state, path

    def begin(self, markets):
        check_key(self.k)
        if self.state["pending"]:
            self.finish(cancel=True)
        have = self.k.private("Balance")

        def owned(asset):
            short = asset[1:] if len(asset) == 4 and asset[0] in "XZ" else asset
            return sum(float(v) for name, v in have.items() if name in (asset, short, short + ".F"))

        for coin, m in markets.items():
            if owned(m["base"]) < self.state["coins"][coin] * 0.999:
                raise Stop("Kraken holds less %s than the bot bought. Was some sold or moved by hand?" % coin)
            if owned(m["quote"]) < self.state["cash"] * 0.999:
                raise Stop("Kraken holds less %s than the bot was given" % QUOTE)

    def find(self, p):
        if p["txid"]:
            return self.k.private("QueryOrders", txid=p["txid"]).get(p["txid"])
        for name, key in (("OpenOrders", "open"), ("ClosedOrders", "closed")):
            for txid, o in self.k.private(name, cl_ord_id=p["id"])[key].items():
                if o.get("cl_ord_id") == p["id"]:
                    p["txid"] = txid
                    return o
        return None

    def finish(self, cancel=False, patience=0):
        """Wait for the pending order to end, then book what it filled. False if it never arrived."""
        p, end = self.state["pending"], time.time() + patience
        for _ in range(200):
            o = self.find(p)
            if o is None and not p["txid"] and time.time() > p["sent"] + 30:    # past its deadline: it never arrived
                self.state["pending"] = None
                save(self.path, self.state)
                return False
            if o and o["status"] in DONE:
                book(self.state, p["coin"], p["side"], float(o["vol_exec"]), float(o["cost"]), float(o["fee"]))
                self.state["pending"] = None
                save(self.path, self.state)
                return Decimal(o["vol_exec"])
            if o and (cancel or time.time() > end):
                try:
                    self.k.private("CancelOrder", txid=p["txid"])
                except Stop:
                    pass                                            # it may have just ended; look again
            time.sleep(10)
        raise Stop("an order did not end; it is written down and will be looked up next time")

    def send(self, coin, side, size, price, m, waits):
        now = time.time()
        p = {"id": "t" + secrets.token_hex(8), "txid": "", "coin": coin, "side": side, "sent": now}
        self.state["pending"] = p
        save(self.path, self.state)
        late = dt.datetime.fromtimestamp(now + 15, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        terms = {"oflags": "post,fciq", "timeinforce": "GTD", "expiretm": "+%d" % (PATIENCE + 60)} if waits else \
            {"oflags": "fciq", "timeinforce": "IOC"}
        problem = None
        try:
            got = self.k.private("AddOrder", pair=m["pair"], type=side, ordertype="limit", volume=format(size, "f"),
                                 price=format(price, "f"), cl_ord_id=p["id"], deadline=late, **terms)
            p["txid"] = got["txid"][0]
            save(self.path, self.state)
        except (Stop, OSError, ValueError, KeyError, IndexError) as e:
            problem = e                                             # it may still have arrived: look for it
        filled = self.finish(patience=PATIENCE if waits else 0)
        if filled is False:
            raise Stop("an order was not accepted: %s" % problem)
        return filled

    def trade(self, coin, side, size, m):
        if m["status"] != "online":
            raise Stop("%s is not trading normally: %s" % (coin, m["status"]))
        size -= self.send(coin, side, size, m["bid"] if side == "buy" else m["ask"], m, waits=True)
        size = down(size, m["lot"])
        m = self.k.market(coin)
        if not big_enough(m, size):
            return
        price = m["ask"] * (1 + REACH) if side == "buy" else m["bid"] * (1 - REACH)
        if side == "buy":                                           # the price may have moved while waiting
            size = min(size, affordable(self.state, price, m))
            if not big_enough(m, size):
                return
        price = (price / m["tick"]).to_integral_value(ROUND_DOWN if side == "buy" else ROUND_UP) * m["tick"]
        self.send(coin, side, size, price, m, waits=False)


def check_key(kraken):
    has = set(kraken.private("GetApiKeyInfo")["permissions"])
    if has - ALLOWED:
        raise Stop("this key can do more than trade (%s). Make one without that" % ", ".join(sorted(has - ALLOWED)))
    if NEEDED - has:
        raise Stop("this key is missing: " + ", ".join(sorted(NEEDED - has)))


# --------------------------------------------------------------------- run

def affordable(state, price, m):
    return down(Decimal(state["cash"]) / (price * (1 + Decimal(TAKER))), m["lot"])


def run(kraken, broker_type, path, today):
    state = json.loads(path.read_text())
    broker = broker_type(kraken, state, path)
    markets = {c: kraken.market(c) for c in COINS}
    broker.begin(markets)
    worth = state["cash"] + sum(state["coins"][c] * float(markets[c]["bid"]) for c in COINS)
    state["peak"] = max(state["peak"], worth)
    fall = 1 - worth / state["peak"]
    if fall >= STOP_AT:
        state["halted"] = True
    save(path, state)
    day = str(today)
    if state["halted"]:
        goals = dict.fromkeys(COINS, 0.0)
    elif state["last_day"] == day:
        return "already traded today; worth %.2f %s" % (worth, QUOTE)
    else:
        goals = {c: target(kraken.closes(c, today)) for c in COINS}

    orders = []
    for c, m in markets.items():
        price = float(m["bid"])
        held, want = state["coins"][c] * price / worth, goals[c]
        if abs(want - held) > DRIFT * held or (want == 0 and held > 0):
            size = Decimal(state["coins"][c]) if want == 0 else Decimal(abs(want - held) * worth / price)
            orders.append(("sell" if want < held else "buy", c, size))
    for side, c, size in sorted(orders, reverse=True):              # sells first, they pay for buys
        m = markets[c] if broker_type is Practice else kraken.market(c)
        size = min(down(size, m["lot"]), affordable(state, m["ask"], m)) if side == "buy" else down(size, m["lot"])
        if big_enough(m, size):
            broker.trade(c, side, size, m)

    worth = state["cash"] + sum(state["coins"][c] * float(markets[c]["bid"]) for c in COINS)
    fall = max(0.0, 1 - worth / state["peak"])
    row = {"day": day, "worth": round(worth, 2), "fall_pct": round(100 * fall, 2), "halted": state["halted"],
           **{c + "_pct": round(100 * state["coins"][c] * float(markets[c]["bid"]) / worth, 2) for c in COINS}}
    if state["last_day"] != day:
        log = path.with_suffix(".csv")
        fresh = not log.exists()
        with log.open("a", newline="") as f:
            w = csv.DictWriter(f, row)
            if fresh:
                w.writeheader()
            w.writerow(row)
        state["last_day"] = day
    save(path, state)
    line = "{day}: worth {worth} %s, BTC {BTC_pct}%%, ETH {ETH_pct}%%, {fall_pct}%% below the peak" % QUOTE
    return ("HALTED, a person must look: " if state["halted"] else "") + line.format(**row)


def check(kraken):
    check_key(kraken)
    m = kraken.market("BTC")
    kraken.private("AddOrder", pair=m["pair"], type="buy", ordertype="limit", volume=format(m["least"], "f"),
                   price=format(m["bid"], "f"), oflags="post,fciq", validate="true")
    return "the key works, it can trade and it cannot withdraw"


def main(args):
    kraken = Kraken(os.environ.get("KRAKEN_API_KEY", ""), os.environ.get("KRAKEN_API_SECRET", ""))
    today = dt.datetime.now(dt.timezone.utc).date()
    if args == ["check"]:
        return check(kraken)
    if len(args) == 3 and args[0] == "start-live":
        path, money = Path(args[1]) / "live.json", float(args[2])
        if path.exists():
            raise Stop("live trading was already started; its records are in %s" % path)
        if not 0 < money < math.inf:
            raise Stop("the money must be more than zero")
        check(kraken)
        path.parent.mkdir(parents=True, exist_ok=True)
        save(path, new_state(money))
        return "ready: the bot may use %.2f %s and nothing else" % (money, QUOTE)
    if len(args) == 2 and args[0] in ("practice", "live"):
        path = Path(args[1]) / (args[0] + ".json")
        if not path.exists():
            if args[0] == "live":
                raise Stop("live trading was never started: see start-live")
            path.parent.mkdir(parents=True, exist_ok=True)
            save(path, new_state(PRACTICE_MONEY))
        return run(kraken, Live if args[0] == "live" else Practice, path, today)
    raise SystemExit(__doc__)


if __name__ == "__main__":
    try:
        print(main(sys.argv[1:]))
    except (Stop, OSError) as problem:
        raise SystemExit("STOPPED: %s" % problem)
