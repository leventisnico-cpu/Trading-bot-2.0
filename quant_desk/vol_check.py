"""Which volatility forecast is best? Usage: python3 quant_desk/vol_check.py   (daily SPY and VIX from Yahoo)

Written down before the first run: four models, nothing tuned, scored on 2010 onwards with QLIKE against
the day's variance (gap squared plus Garman-Klass). The report uses the one with the lowest average loss,
if it beats the team's 14-day figure with t above 2 (losses averaged by month, so days that hang together count once).
"""

import numpy as np
import pandas as pd

import report
from quant_desk import formulas as f

if __name__ == "__main__":
    d = report.daily()
    v = f.day_variance(d.open, d.high, d.low, d.close, d.close.shift()).copy()
    d, v = d.iloc[1:], v[1:]
    n = len(d)
    r = d.close.pct_change()
    models = {"team: 14-day": (r.rolling(14).std() ** 2).shift().to_numpy(), "EWMA": f.ewma(v)[:n], "HAR": f.har(v)[:n], "HAR and VIX": f.har(v, d.vix)[:n]}
    ok = (d.index >= "2010-01-01") & np.all([np.isfinite(m) for m in models.values()], axis=0)
    loss = pd.DataFrame({k: f.qlike(v[ok], m[ok]) for k, m in models.items()}, d.index[ok])
    print(f"{ok.sum()} days, {d.index[ok][0].date()} to {d.index[ok][-1].date()}")
    month = loss.groupby(loss.index.strftime("%Y-%m")).mean()
    for k, m in models.items():
        gain = month["team: 14-day"] - month[k]
        t = gain.mean() / gain.std() * len(gain) ** 0.5 if k != "team: 14-day" else 0
        # second yardstick, added after the first run: plain squared close-to-close moves, which no model was fitted to
        plain = lambda y: np.log(y[ok] ** 2) + r[ok] ** 2 / y[ok] ** 2
        g2 = plain(np.sqrt(models["team: 14-day"])) - plain(np.sqrt(m))
        g2 = g2.groupby(g2.index.strftime("%Y-%m")).mean()
        t2 = g2.mean() / g2.std() * len(g2) ** 0.5 if k != "team: 14-day" else 0
        z = r[ok].abs() / np.sqrt(m[ok])
        print(f"{k:14s} loss {loss[k].mean():.3f}  since 2024 {loss[k]['2024':].mean():.3f}  t against team {t:5.2f}, on plain squared moves {t2:5.2f}  days inside 1 sd {100 * (z < 1).mean():.0f}%  inside 2 sd {100 * (z < 2).mean():.0f}%")
