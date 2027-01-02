"""python3 research/kraken/run.py   Compares the four ideas in RULES.md at Kraken's fees."""

import concurrent.futures
import io
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "new_markets"))
import run as ours  # noqa: E402

END = "2026-12-28"
PERIODS = {"2018-2023": ("2018-01-01", "2023-12-31"), "2024-2026": ("2024-01-01", END)}
TAKER, MAKER = 0.0085, 0.0040
CHANNELS = (5, 10, 20, 30, 60, 90, 150, 250, 360)
BINANCE = "https://data.binance.vision/data/spot/%s/klines/%s/1m/%s-1m-%s.zip"


def donchian(close, n):
    """1 while long. In at a new n-day high, out below the highest channel middle seen since."""
    high, low = close.rolling(n).max().to_numpy(), close.rolling(n).min().to_numpy()
    c, out, held, stop = close.to_numpy(), np.zeros(len(close)), False, 0.0
    for i in range(len(c)):
        if np.isnan(high[i]):
            continue
        mid = (high[i] + low[i]) / 2
        if held:
            stop = max(stop, mid)
            held = c[i] > stop
        elif c[i] >= high[i]:
            held, stop = True, mid
        out[i] = held
    return pd.Series(out, close.index)


def dip(close):
    mean, sd = close.rolling(20).mean(), close.rolling(20).std()
    s = pd.Series(np.nan, close.index)
    s[close < mean - 2 * sd] = 1.0
    s[close >= mean] = 0.0
    return s.ffill().fillna(0)


def grid(price, step=0.02, rungs=10, fee=MAKER):
    """Equity of a grid bot that starts with 1. Each rung holds the same amount of money."""
    p, out = price.tolist(), np.empty(len(price))
    cash, coin = 1.0, 0.0
    line = None
    for i, x in enumerate(p):
        if line is None or x > line[-1] * (1 + step) or x < line[0] / (1 + step):
            worth = cash + coin * x
            line = x * (1 + step) ** np.arange(-rungs, rungs + 1)
            lot = worth / (2 * rungs)
            want = rungs * lot / x                       # one lot for every rung above the price
            worth -= abs(want - coin) * x * fee
            cash, coin = worth - want * x, want
            at = rungs                                   # index of the last rung traded
            bought = {k: lot / x for k in range(rungs + 1, 2 * rungs + 1)}   # coins sold at rung k
        while at < 2 * rungs and x >= line[at + 1]:
            at += 1
            q = bought.pop(at, 0.0)
            cash, coin = cash + q * line[at] * (1 - fee), coin - q
        while at > 0 and x <= line[at - 1]:
            at -= 1
            spend = min(lot, cash)
            q = spend * (1 - fee) / line[at]
            bought[at + 1] = bought.get(at + 1, 0.0) + q
            cash, coin = cash - spend, coin + q
        out[i] = cash + coin * x
    return pd.Series(out, price.index)


def minutes(symbol):
    """Minute closes. Hourly ones miss most of the back and forth a grid bot lives on."""
    months = [str(m) for m in pd.period_range("2017-12", "2026-12", freq="M")]
    days = [str(d.date()) for d in pd.date_range("2026-12-01", END)]

    def get(url):
        try:
            z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(url, timeout=60).read()))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
        f = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 4]).astype(float)
        t = f[0].where(f[0] < 1e14, f[0] / 1000)         # microseconds since 2025
        return pd.Series(f[4].to_numpy(), pd.to_datetime(t.astype("int64"), unit="ms"))

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        got = list(pool.map(get, [BINANCE % ("monthly", symbol, symbol, m) for m in months]))
        missing = [m for m, g in zip(months, got) if g is None]
        if missing not in ([], ["2026-12"]):
            raise SystemExit("no prices for %s in %s" % (symbol, missing))
        if missing:
            got += pool.map(get, [BINANCE % ("daily", symbol, symbol, d) for d in days])
    s = pd.concat([g for g in got if g is not None]).sort_index()
    return s[~s.index.duplicated()]


def grid_days(symbol):
    """Daily returns of the grid bot on one coin, with Kraken's fee and with none."""
    s = minutes(symbol)
    return [pd.concat([grid(s[a:b], fee=fee).resample("D").last().pct_change().fillna(0) for a, b in PERIODS.values()])
            for fee in (MAKER, 0.0)]


def stats(r, start, end):
    r = r[start:end]
    curve = (1 + r).cumprod()
    return (r.mean() / r.std() * 365 ** 0.5, 100 * (curve.iloc[-1] ** (365 / len(r)) - 1),
            100 * (1 - curve / curve.cummax().clip(lower=1)).max())


def main():
    px, trend, base = ours.crypto(END)
    close = px.xs("close", axis=1, level=1)
    signals = {
        "T trend": trend,
        "D Donchian": pd.DataFrame({s: sum(donchian(close[s].dropna(), n) for n in CHANNELS) / len(CHANNELS) for s in close}),
        "M buy the dip": pd.DataFrame({s: dip(close[s].dropna()) for s in close}),
        "always long": pd.DataFrame(1.0, close.index, close.columns),
    }
    runs, turns = {}, {}
    for name, sig in signals.items():
        runs[name], w = ours.simulate(px, sig * base, TAKER)
        free, _ = ours.simulate(px, sig * base, 0.0)
        turns[name] = 100 * (free - runs[name])["2018":].mean() * 365
    runs["T at 0.45%"], _ = ours.simulate(px, trend * base, MAKER + 0.0005)
    runs["D at 0.45%"], _ = ours.simulate(px, signals["D Donchian"] * base, MAKER + 0.0005)
    with concurrent.futures.ProcessPoolExecutor(2) as pool:
        for label, pair in zip(("G grid bot", "G with no fee"), zip(*pool.map(grid_days, ("BTCUSDT", "ETHUSDT")))):
            runs[label] = sum(pair) / 2
    runs["half BTC half ETH"] = pd.concat([close[a:b].pct_change(fill_method=None).mean(axis=1) for a, b in PERIODS.values()])
    for name, r in runs.items():
        print("%-18s" % name, *("| %s Sharpe %5.2f  %6.1f%%/yr  fall %5.1f%%" % ((p,) + stats(r, *ab))
                                for p, ab in PERIODS.items()),
              "| fees %.1f%%/yr" % turns[name] if name in turns else "")
    print("\nD at larger sizes, 0.85% cost")
    for k in (1, 2.5, 5):
        r, w = ours.simulate(px, signals["D Donchian"] * (base * k).clip(upper=0.5), TAKER)
        print("%3.0f%% swing per coin" % (4 * k), *("| Sharpe %5.2f  %6.1f%%/yr  fall %5.1f%%" % stats(r, *ab) for ab in PERIODS.values()),
              *("| %s %.1f%%" % (y, 100 * ((1 + g).prod() - 1)) for y, g in r["2024":].groupby(r["2024":].index.year)))


if __name__ == "__main__":
    main()
