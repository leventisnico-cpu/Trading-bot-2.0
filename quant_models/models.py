"""Four models from Nico's reference document. Each uses only what was known before the day it speaks about."""

import math
import warnings

import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import norm

warnings.filterwarnings("ignore")


def garch(r, window=1000, every=21):
    """One-day variance forecasts of GARCH(1,1) with Student-t shocks. out[i] is for day i; the last one is for tomorrow."""
    from arch import arch_model
    x = 100 * np.asarray(r, float)
    out = np.full(len(x) + 1, np.nan)
    for i in range(window, len(x) + 1):
        if (i - window) % every == 0:
            past = x[i - window:i]
            p = arch_model(past, vol="GARCH", p=1, q=1, dist="t").fit(disp="off").params
            v = past.var()
            for e in past - p["mu"]:
                v = p["omega"] + p["alpha[1]"] * e * e + p["beta[1]"] * v
        else:
            v = p["omega"] + p["alpha[1]"] * (x[i - 1] - p["mu"]) ** 2 + p["beta[1]"] * v
        out[i] = v / 1e4
    return out


def regimes(r, first=1000, every=63):
    """Filtered chance that the market is in the wilder of two hidden states. out[i] uses days up to i - 1; the last one is for tomorrow."""
    from hmmlearn.hmm import GaussianHMM
    x = 100 * np.asarray(r, float)
    out = np.full(len(x) + 1, np.nan)
    for start in range(first, len(x) + 1, every):
        m = GaussianHMM(2, "diag", n_iter=200, random_state=0).fit(x[:start, None])
        sd = np.sqrt(m.covars_.reshape(2, -1)[:, 0])
        wild = int(sd.argmax())
        p = m.startprob_
        for i in range(min(start + every, len(x) + 1)):
            if i >= start:
                out[i] = (p @ m.transmat_ if i else p)[wild]         # the chance for day i itself
            if i < len(x):
                q = (p @ m.transmat_ if i else p) * norm.pdf(x[i], m.means_[:, 0], sd)
                p = q / q.sum()
    return out


class Merton:
    """A normal move plus a Poisson number of normal jumps."""

    def __init__(self, x, most=10):
        x, self.k = np.asarray(x, float), np.arange(most + 1)
        s = x.std()
        starts = [(x.mean(), math.log(s * a), math.log(l), 0.0, math.log(s * b)) for a in (0.5, 0.8) for l in (0.1, 0.5) for b in (1, 2)]
        bounds = [(None, None), (math.log(s / 20), None), (math.log(0.001), math.log(3)), (None, None), (math.log(s / 20), None)]
        best = min((minimize(lambda q: -np.log(self._pdf(x, q)).sum(), q0, bounds=bounds, method="L-BFGS-B") for q0 in starts), key=lambda z: z.fun)
        self.q, self.fit = best.x, -best.fun

    def _parts(self, q):
        m, s, l, a, b = q[0], *np.exp(q[1:3]), q[3], math.exp(q[4])
        w = np.exp(-l + self.k * math.log(l) - gammaln(self.k + 1))
        return w / w.sum(), m + self.k * a, np.sqrt(s * s + self.k * b * b)

    def _pdf(self, x, q):
        w, m, s = self._parts(q)
        return (w * norm.pdf(x[:, None], m, s)).sum(1) + 1e-300

    def loss(self, chance):
        """The loss (positive) that is passed with this chance."""
        w, m, s = self._parts(self.q)
        lo, hi = -50.0, 50.0
        for _ in range(80):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if (w * norm.cdf(mid, m, s)).sum() < chance else (lo, mid)
        return -lo
