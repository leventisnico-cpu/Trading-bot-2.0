"""Published quant fund formulas for one-market day trading. Pure: numbers in, numbers out. Sources in FORMULAS.md.

Returns are fractions (0.01 is 1%). Nothing here decides a trade.
"""

import math

import numpy as np

from mini_prop_os.quant.statistics import _norm_cdf as cdf

# --- how much will it move ---------------------------------------------------------------------


def day_variance(o, h, l, c, before):
    """One day's variance from four prices and yesterday's close: overnight gap squared plus Garman-Klass (1980)."""
    o, h, l, c, before = (np.log(np.asarray(x, float)) for x in (o, h, l, c, before))
    inside = 0.5 * (h - l) ** 2 - (2 * math.log(2) - 1) * (c - o) ** 2
    return np.maximum((o - before) ** 2 + inside, 1e-8)


def ewma(v, keep=0.94):
    """RiskMetrics (1996). out[i] is the forecast for day i, from days before i. The first is not a number."""
    v = np.asarray(v, float)
    out = np.full(len(v) + 1, np.nan)
    out[1] = v[0]
    for i in range(1, len(v)):
        out[i + 1] = keep * out[i] + (1 - keep) * v[i]
    return out


def har(v, fear=None, window=1000, every=21):
    """HAR (Corsi 2009) on logs: tomorrow from the last day, week and month, and `fear` (VIX close) if given.

    out[i] is the forecast for day i. Fitted only on the `window` days before, again every `every` days.
    """
    y = np.log(np.asarray(v, float))
    n = len(y)
    total = np.concatenate([[0.0], np.cumsum(y)])
    x = np.full((n + 1, 4 + (fear is not None)), np.nan)
    x[:, 0] = 1
    for col, days in ((1, 1), (2, 5), (3, 22)):
        x[days:, col] = (total[days:] - total[:-days]) / days
    if fear is not None:
        x[1:, 4] = 2 * np.log(np.asarray(fear, float))
    out = np.full(n + 1, np.nan)
    fit = None
    for i in range(22 + window, n + 1):
        if fit is None or (i - 22 - window) % every == 0:
            a, b = x[i - window:i], y[i - window:i]
            fit = np.linalg.lstsq(a, b, rcond=None)[0]
            extra = np.var(b - a @ fit, ddof=len(fit)) / 2          # the average of e^x is above e^(the average of x)
        out[i] = math.exp(x[i] @ fit + extra)
    return out


def qlike(real, forecast):
    """Loss of a variance forecast, per day (Patton 2011). 0 is perfect; right on average even when `real` is noisy."""
    r = np.asarray(real, float) / np.asarray(forecast, float)
    return r - np.log(r) - 1


def reach(level, sd):
    """Chance, with no edge at all, of (ending beyond, touching) a level this far away when the move has this sd."""
    if level <= 0:
        return 0.5, 1.0
    if sd <= 0:
        return 0.0, 0.0
    end = 1 - cdf(level / sd)
    return end, 2 * end                                             # reflection principle


# --- is there an edge -------------------------------------------------------------------------------


def expected(x):
    """Average, its standard error, t, and the 95% range."""
    x = np.asarray(x, float)
    if len(x) < 2:
        return None
    mean, se = float(x.mean()), float(x.std(ddof=1) / math.sqrt(len(x)))
    return {"n": len(x), "mean": mean, "se": se, "t": mean / se if se > 0 else 0.0, "low": mean - 1.96 * se, "high": mean + 1.96 * se}


def crowd(means, errors):
    """Empirical Bayes (Efron and Morris 1975): what all tried strategies say about any one: their average, their true spread, the error of that average."""
    m, s = np.asarray(means, float), np.asarray(errors, float)
    spread = 0.0
    for _ in range(200):                                            # Paule-Mandel: the spread that explains the scatter
        w = 1 / (s ** 2 + spread)
        centre = float((w * m).sum() / w.sum())
        gap = float((w * (m - centre) ** 2).sum()) - (len(m) - 1)
        if gap <= 0 and spread == 0:
            break
        step = gap / float((w ** 2 * (m - centre) ** 2).sum())
        spread = max(0.0, spread + step)
        if abs(step) < 1e-9 * (spread + 1e-18):
            break
    return centre, math.sqrt(spread), 1 / math.sqrt(float((1 / (s ** 2 + spread)).sum()))


def shrink(mean, se, centre, spread, centre_error=0.0):
    """The believable average and its error, after pulling the measured one towards the crowd."""
    w = spread ** 2 / (spread ** 2 + se ** 2)
    return centre + w * (mean - centre), math.sqrt(w * se ** 2 + ((1 - w) * centre_error) ** 2)


# --- how big ---------------------------------------------------------------------------------------------


def kelly(mean, se, var, part=0.5, cap=2.0):
    """Position as a multiple of the account. Kelly mean/var, cut for an uncertain mean (after Baker and McHale 2013), halved, capped. Never below 0."""
    if mean <= 0 or var <= 0:
        return 0.0
    return min(cap, part * mean ** 2 / (mean ** 2 + se ** 2) * mean / var)


def steady_size(base, normal, forecast, cap=2.0):
    """Volatility targeting (Moreira and Muir 2017): smaller on wild days, larger on calm ones, `base` on a normal day."""
    return min(cap, base * normal / forecast) if forecast > 0 else 0.0


# --- what can go wrong ------------------------------------------------------------------------------------


def tail(x, worst=0.05):
    """(value at risk, expected shortfall) as positive losses: the 1-in-20 loss, and the average of the worst 1 in 20."""
    x = np.sort(np.asarray(x, float))
    k = max(1, int(len(x) * worst))
    return max(0.0, -float(x[k - 1])), max(0.0, -float(x[:k].mean()))


def ruin(x, size, trades, fall=0.06, goal=None, runs=20000, seed=1):
    """Draws past trades at random. Chance the account falls `fall` below its best, and of reaching `goal` first (None: no goal)."""
    x = np.asarray(x, float) * size
    pick = np.random.default_rng(seed).choice(x, (runs, trades))
    e = np.cumprod(1 + pick, axis=1)
    best = np.maximum(np.maximum.accumulate(e, axis=1), 1.0)
    when = lambda hit: np.where(hit.any(axis=1), hit.argmax(axis=1), trades)
    failed = when(e <= best * (1 - fall))
    made = when(e >= 1 + goal) if goal else np.full(runs, trades)
    return float((failed < made).mean()), float((made < failed).mean())


# --- what it costs ----------------------------------------------------------------------------------------


def impact(shares, volume, sd, y=1.0):
    """Square-root law: how far an order pushes the price, from its share of the day's volume and the day's sd."""
    return y * sd * math.sqrt(shares / volume) if volume > 0 else 0.0


def round_trip(shares, price, volume, sd, half_spread=0.005, fee=0.0):
    """Dollars to get in and out: half the spread and fees each side, and the push."""
    return 2 * shares * (half_spread + fee + price * impact(shares, volume, sd))


# --- joining opinions -----------------------------------------------------------------------------------------


def skill(views, moves):
    """Information coefficient: correlation of views (+1, 0, -1) with what came next, and its t."""
    a, b = np.asarray(views, float), np.asarray(moves, float)
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return None
    ic = float(np.corrcoef(a, b)[0, 1])
    return ic, ic * math.sqrt((len(a) - 2) / max(1e-12, 1 - ic * ic))


def blend(ics, together, pull=0.5):
    """Grinold and Kahn: weights = inverse correlation of the views times their skill. `pull` moves the correlations towards none."""
    c = np.asarray(together, float)
    c = (1 - pull) * c + pull * np.eye(len(c))
    w = np.linalg.solve(c, np.asarray(ics, float))
    return w / np.abs(w).sum() if np.abs(w).sum() > 0 else w


def looks_needed(ic, t=2.0):
    """Fundamental law turned round: independent looks before a skill of `ic` shows at this t."""
    return math.ceil((t / ic) ** 2)
