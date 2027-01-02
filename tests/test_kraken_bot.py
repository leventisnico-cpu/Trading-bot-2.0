"""The Kraken bot against a pretend exchange. No network."""

import datetime as dt
import importlib.util
import json
from decimal import Decimal as D
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bot = load("kraken_bot_under_test", "kraken_bot/bot.py")
DAY = dt.date(2027, 1, 2)
TRADE_KEY = sorted(bot.NEEDED)


def rising():
    wiggle = np.random.default_rng(3).normal(0.002, 0.02, 719)
    return list(100 * np.exp(np.cumsum(wiggle))) + [1e4]        # ends at a new high


class Exchange(bot.Kraken):
    """Kraken's replies. `fill` is how much of a waiting order fills; `lose` is raised after an order arrives."""

    def __init__(self, closes=None, balance=None, fill=1.0, lose=None, reject=False, permissions=TRADE_KEY):
        super().__init__("k", "s")
        self.now, self.fill, self.lose, self.reject = 1_800_000_000.0, fill, lose, reject
        self.permissions = permissions
        self.prices = {"BTC": 1000.0, "ETH": 100.0}
        self.daily = closes or [100.0 * (1 + 0.01 * (i % 2)) for i in range(718)] + [150.0]
        self.have = balance or {"ZCAD": 10_000.0, "XXBT": 0.0, "XETH": 0.0}
        self.orders, self.sent = {}, []

    def public(self, name, **a):
        coin = "BTC" if "XBT" in a["pair"] else "ETH"
        if name == "AssetPairs":
            return {a["pair"]: {"base": "XXBT" if coin == "BTC" else "XETH", "quote": "ZCAD", "status": "online",
                                "tick_size": "0.1", "lot_decimals": 8, "ordermin": "0.0001", "costmin": "0.5"}}
        if name == "Ticker":
            return {a["pair"]: {"b": [str(self.prices[coin])], "a": [str(self.prices[coin] + 1)]}}
        midnight = int(dt.datetime(DAY.year, DAY.month, DAY.day, tzinfo=dt.timezone.utc).timestamp())
        n = len(self.daily)
        bars = [[midnight - 86400 * (n - i), "1", "1", "1", str(c), "1", "1", 1] for i, c in enumerate(self.daily)]
        return {"X": bars + [[midnight, "1", "1", "1", "7777", "1", "1", 1]], "last": 1}

    def private(self, name, **a):
        if name == "GetApiKeyInfo":
            return {"permissions": self.permissions}
        if name == "Balance":
            return {k: str(v) for k, v in self.have.items()}
        if name == "AddOrder":
            self.sent.append(a)
            if self.reject:
                raise bot.Stop("Kraken said: EOrder:Insufficient funds")
            part = self.fill if "post" in a["oflags"] else 1.0
            size, price = D(a["volume"]), D(a["price"])
            done = size * D(str(part))
            tx = "T%d" % len(self.sent)
            self.orders[tx] = {"cl_ord_id": a["cl_ord_id"], "status": "closed" if part == 1 or "post" not in a["oflags"] else "open",
                               "vol_exec": str(done), "cost": str(done * price), "fee": str(done * price * D("0.004"))}
            way = 1 if a["type"] == "buy" else -1
            base = "XXBT" if "XBT" in a["pair"] else "XETH"
            self.have[base] += way * float(done)
            self.have["ZCAD"] -= way * float(done * price) + float(done * price) * 0.004
            if self.lose:
                raise self.lose
            return {"txid": [tx]}
        if name == "QueryOrders":
            return {a["txid"]: self.orders[a["txid"]]}
        if name in ("OpenOrders", "ClosedOrders"):
            is_open = name == "OpenOrders"
            return {"open" if is_open else "closed": {
                t: o for t, o in self.orders.items() if (o["status"] == "open") == is_open}}
        if name == "CancelOrder":
            self.orders[a["txid"]]["status"] = "canceled"
            return {"count": 1}
        raise AssertionError(name)


@pytest.fixture
def go(tmp_path, monkeypatch):
    path = tmp_path / "live.json"
    bot.save(path, bot.new_state(1000.0))

    def run(ex, kind=bot.Live, day=DAY):
        monkeypatch.setattr(bot.time, "time", lambda: ex.now)
        monkeypatch.setattr(bot.time, "sleep", lambda s: setattr(ex, "now", ex.now + s))
        return bot.run(ex, kind, path, day)

    run.path = path
    run.state = lambda: json.loads(path.read_text())
    run.write = lambda s: bot.save(path, s)
    return run


def test_signature_matches_krakens_published_example():
    body = "nonce=1616492376594&ordertype=limit&pair=XBTUSD&price=37500&type=buy&volume=1.25"
    secret = "kQH5HW/8p1uGOVjbgWA7FunAmGO8lsSUXNsu3eow76sz84Q18fWxnyRzBHCd3pd5nE9qa99HAZtuZuj6F1huXg=="
    assert bot.sign("/0/private/AddOrder", body, 1616492376594, secret) == \
        "4/dpxb3iT4tp/ZCVEwSnEsLxx0bqyhLpdfOpc6fn7OR8+UClSV5n9E6aSS8MPtnRfp32bAb0nmbRn6H8ndwLUQ=="


def test_signal_and_size_are_the_ones_that_were_tested():
    research = load("kraken_research_under_test", "research/kraken/run.py")
    rng = np.random.default_rng(0)
    for _ in range(5):
        close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.001, 0.03, 719))))
        for n in bot.CHANNELS:
            assert bot.channel(list(close), n) == bool(research.donchian(close, n).iloc[-1])
        signal = sum(research.donchian(close, n).iloc[-1] for n in bot.CHANNELS) / 9
        vol = close.pct_change().rolling(60).std().iloc[-1] * 365 ** 0.5
        assert bot.target(list(close)) == pytest.approx(signal * min(0.5, 0.04 / vol))


def test_buys_inside_its_money_and_only_once_a_day(go):
    ex = Exchange()
    go(ex)
    s, sent = go.state(), len(ex.sent)
    assert sent == 2 and all(s["coins"].values())
    spent = 1000 - s["cash"]
    assert 0 < spent < 1000 and ex.have["ZCAD"] == pytest.approx(10_000 - spent)
    assert "already traded" in go(ex) and len(ex.sent) == sent


def test_unfinished_bar_is_not_used():
    assert 7777.0 not in Exchange().closes("BTC", DAY)


def test_lost_reply_is_looked_up_and_never_sent_twice(go):
    ex = Exchange(lose=TimeoutError("no reply"))
    go(ex)
    assert len(ex.sent) == 2
    assert go.state()["coins"]["BTC"] == pytest.approx(ex.have["XXBT"])


def test_crash_while_sending_is_settled_by_the_next_run(go):
    ex = Exchange(lose=KeyboardInterrupt())                     # dies after Kraken has the order
    with pytest.raises(KeyboardInterrupt):
        go(ex)
    assert go.state()["pending"]
    ex.lose = None
    go(ex)
    s = go.state()
    assert s["pending"] is None and len(ex.sent) == 2
    for coin, name in (("BTC", "XXBT"), ("ETH", "XETH")):
        assert s["coins"][coin] == pytest.approx(ex.have[name])


def test_part_filled_order_is_cancelled_and_the_rest_taken(go):
    ex = Exchange(fill=0.25)
    go(ex)
    assert [("post" in o["oflags"]) for o in ex.sent] == [True, False, True, False]
    first, second = (D(o["volume"]) for o in ex.sent[:2])
    assert second == pytest.approx(first * D("0.75"), abs=D("0.0000001"))
    assert go.state()["coins"]["ETH"] + go.state()["coins"]["BTC"] == pytest.approx(ex.have["XXBT"] + ex.have["XETH"])


def test_refused_order_stops_and_changes_no_books(go):
    ex = Exchange(reject=True)
    with pytest.raises(bot.Stop, match="Insufficient"):
        go(ex)
    assert go.state()["cash"] == 1000 and go.state()["pending"] is None and len(ex.sent) == 1


def test_order_krakens_lookup_cannot_see_yet_is_kept(go, monkeypatch):
    ex = Exchange()
    real = ex.private
    monkeypatch.setattr(ex, "private", lambda name, **a: {} if name == "QueryOrders" else real(name, **a))
    with pytest.raises(bot.Stop, match="did not end"):
        go(ex)
    assert go.state()["pending"]["txid"]


@pytest.mark.parametrize("extra", ["withdraw-funds", "add-withdraw-address", "update-withdraw-address"])
def test_key_that_could_move_money_out_is_refused(go, extra):
    ex = Exchange(permissions=TRADE_KEY + [extra])
    with pytest.raises(bot.Stop, match="more than trade"):
        go(ex)
    assert not ex.sent


def test_ten_percent_fall_sells_only_its_own_coins_and_stays_stopped(go):
    s = bot.new_state(1000.0)
    s.update(cash=500.0, coins={"BTC": 0.39, "ETH": 0.0})              # worth 890 at 1000
    go.write(s)
    ex = Exchange(balance={"ZCAD": 10_000.0, "XXBT": 2.0, "XETH": 5.0})  # Nico's own coins are here too
    assert "HALTED" in go(ex)
    assert ex.have["XXBT"] == pytest.approx(1.61) and ex.have["XETH"] == 5.0
    n = len(ex.sent)
    assert "HALTED" in go(ex, day=DAY + dt.timedelta(1)) and len(ex.sent) == n


def test_stops_when_the_account_holds_less_than_its_books(go):
    s = bot.new_state(1000.0)
    s["coins"]["BTC"] = 0.1
    go.write(s)
    ex = Exchange(balance={"ZCAD": 10_000.0, "XXBT": 0.05, "XETH": 0.0})
    with pytest.raises(bot.Stop, match="moved by hand"):
        go(ex)
    assert not ex.sent


@pytest.mark.parametrize("bad", [
    lambda c: c[:-400],                                   # too little history
    lambda c: c[:-1] + [c[-1] * 3],                       # impossible jump
    lambda c: c[:-1] + [0.0],
])
def test_bad_prices_trade_nothing(go, bad):
    ex = Exchange(closes=bad(rising()[:719]))
    with pytest.raises(bot.Stop):
        go(ex)
    assert not ex.sent


def test_late_prices_trade_nothing(go):
    ex = Exchange()
    with pytest.raises(bot.Stop, match="late"):
        go(ex, day=DAY + dt.timedelta(3))
    assert not ex.sent


def test_practice_sends_nothing_and_pays_the_higher_fee(go):
    ex = Exchange()
    go(ex, bot.Practice)
    s = go.state()
    assert not ex.sent
    spent = sum(s["coins"][c] * (ex.prices[c] + 1) for c in s["coins"])
    assert 1000 - s["cash"] == pytest.approx(spent * 1.008)


def test_live_needs_to_be_started_by_hand(tmp_path):
    with pytest.raises(bot.Stop, match="never started"):
        bot.main(["live", str(tmp_path)])
