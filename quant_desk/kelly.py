"""Kelly growth surface, the estimates that go into it, results in R, correlations, summary. Pure.

    g(f, p) = p ln(1 + f b) + (1 - p) ln(1 - f)

f: part of the account lost when a trade loses. p: chance of a win. b: average win divided by average loss.
1R is the average loss, because the team's rules have no fixed stop. Sizes trades; never picks them.
"""

import math

import numpy as np


def growth(f, p, b):
    """Growth of the account per trade, in logs."""
    f = np.asarray(f, float)
    return p * np.log1p(f * b) + (1 - p) * np.log1p(-f)


def best(p, b):
    """The f with the most growth: p - (1 - p) / b, never below 0."""
    return max(0.0, p - (1 - p) / b)


def break_even(b):
    return 1 / (1 + b)


def estimate(x, day=None, runs=10000, seed=1):
    """p, b, best f and edge from trade results after costs. The 95% ranges draw whole days again at random, because trades of one day go together."""
    x = np.asarray(x, float)
    _, at = np.unique(np.arange(len(x)) if day is None else np.asarray(day), return_inverse=True)
    n, k = len(x), at.max() + 1
    parts = np.stack([np.bincount(at, w, k) for w in (np.ones(n), x > 0, np.where(x > 0, x, 0), np.where(x > 0, 0, -x))])

    def numbers(count, wins, won, lost):
        p, b = wins / count, (won / wins) / (lost / (count - wins))
        return p, b, p * b - (1 - p), p - (1 - p) / b

    pick = np.random.default_rng(seed).multinomial(k, np.full(k, 1 / k), runs) @ parts.T
    pick = pick[(pick[:, 1] > 0) & (pick[:, 1] < pick[:, 0]) & (pick[:, 3] > 0)]
    span = [[round(float(q), 4) for q in np.quantile(v, (0.025, 0.975))] for v in numbers(*pick.T)]
    p, b, edge, f = (float(v) for v in numbers(*parts.sum(axis=1)))
    return {"n": n, "days": int(k), "p": round(p, 4), "p_range": span[0], "b": round(b, 4), "b_range": span[1], "average_win": float(x[x > 0].mean()), "average_loss": float(-x[x <= 0].mean()),
            "break_even_p": round(break_even(b), 4), "edge_r": round(edge, 4), "edge_r_range": span[2], "best_f": round(max(0.0, f), 4), "best_f_range": span[3],
            "chance_edge_above_zero": round(float((numbers(*pick.T)[2] > 0).mean()), 3)}


def in_r(x):
    """Results as multiples of the average loss."""
    x = np.asarray(x, float)
    return x / -x[x <= 0].mean()


def density(r, at):
    """Smooth density of results (Gaussian kernel, Silverman's width)."""
    r, at = np.asarray(r, float), np.asarray(at, float)
    q = np.subtract(*np.quantile(r, (0.75, 0.25))) / 1.34
    h = 0.9 * min(r.std(ddof=1), q) * len(r) ** -0.2
    return np.exp(-0.5 * ((at[:, None] - r) / h) ** 2).sum(axis=1) / (len(r) * h * math.sqrt(2 * math.pi))


def real_growth(f, r):
    """Growth per trade over the real results, not just two outcomes. Not a number where one trade would have ended the account."""
    x = 1 + np.multiply.outer(np.asarray(f, float), np.asarray(r, float))
    return np.where((x > 0).all(axis=-1), np.log(np.where(x > 0, x, 1)).mean(axis=-1), np.nan)


def real_best(r):
    """The f with the most growth on the real results. Lower than `best`, because real wins and losses are not all the same size."""
    r = np.asarray(r, float)
    if r.mean() <= 0:
        return 0.0
    low, high = 0.0, 0.999 / -r.min()
    for _ in range(60):                                             # growth has one top: halve on its slope
        mid = (low + high) / 2
        low, high = (mid, high) if (r / (1 + mid * r)).mean() > 0 else (low, mid)
    return low


def same_day_correlation(x, day):
    """Average correlation between two trades of the same day (rho ij), from every pair of trades that shared a day."""
    x, day = np.asarray(x, float), np.asarray(day)
    z = x - x.mean()
    top = pairs = 0.0
    for d in np.unique(day):
        v = z[day == d]
        top += (v.sum() ** 2 - (v ** 2).sum()) / 2
        pairs += len(v) * (len(v) - 1) / 2
    return float(top / pairs / z.var()) if pairs else 0.0


def separate_bets(n, rho):
    """How many independent trades n trades with this correlation are worth."""
    return n / (1 + (n - 1) * max(0.0, rho))
