"""The model diagnostics of Nico's image (2026-12-31), for our own trades. Pure. They measure results; they never pick a trade.

`day` is the result of every trading day in R, with 0 for days without a trade.
"""

import math

import numpy as np


def ratios(day, year=252):
    """Sharpe, Sortino, and the shape of the daily results: skew (gamma 1) and excess kurtosis (gamma 2)."""
    x = np.asarray(day, float)
    m, s = x.mean(), x.std(ddof=1)
    down = math.sqrt((np.minimum(x, 0) ** 2).mean())
    z = (x - m) / x.std() if s > 0 else x * 0
    return {"sharpe": float(math.sqrt(year) * m / s) if s > 0 else 0.0, "sortino": float(math.sqrt(year) * m / down) if down > 0 else None,
            "skew": float((z ** 3).mean()), "excess_kurtosis": float((z ** 4).mean() - 3)}


def luck(x):
    """t of the average, and the chance of one this far from zero, either way, with no edge."""
    x = np.asarray(x, float)
    s = x.std(ddof=1)
    t = float(x.mean() / s * math.sqrt(len(x))) if s > 0 else 0.0
    return t, math.erfc(abs(t) / math.sqrt(2))


def echo(day, lags=20):
    """Autocorrelation of daily results for 1 to `lags` days, and the 95% band of pure chance."""
    z = np.asarray(day, float) - np.mean(day)
    return [float((z[k:] * z[:-k]).sum() / (z ** 2).sum()) for k in range(1, lags + 1)], 1.96 / math.sqrt(len(z))


def grid(series):
    """Correlations between strategies (rho ij) from their daily results, and the average of the pairs."""
    c = np.corrcoef(np.asarray(series, float))
    return c, float(c[np.triu_indices(len(c), 1)].mean())
