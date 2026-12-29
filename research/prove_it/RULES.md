# Three more rules, and what "proven" means

Written 2026-12-29 before any result below was seen. Nico asked to keep replaying trades until a
rule is proven. These are trials 52, 53 and 54 of the project: 40 recorded before, plus 11 holding
periods of the breakout rule that were run that day while matching it to the desk's version.

## A. Weak close, US index funds (trial 52)

- Reason: sellers who must get out before the close push the price down, and buyers are paid for it
  the next day. Published in 2013. It was one half of the project's first combined test.
- SPY, QQQ, DIA, IWM. Strength = (close - low) / (high - low). Below 0.10: buy at that close, sell at
  the next close, unless the signal repeats.
- Size: 0.125% of the account / the fund's daily volatility over 60 days, at most a quarter each.
- Cost 0.02% of the amount traded. Cash earns nothing.
- **2001-2012 is already known for a near-identical version (Sharpe 0.74 as a side result).** It is
  repeated here only as a check. The real test is 2013 onward, never opened for this rule.

## B. Weak close, 20 country funds (trial 53)

- Reason: if A is real, it should also show where nobody in this project has looked.
- EWA EWC EWD EWG EWH EWI EWJ EWK EWL EWM EWN EWO EWP EWQ EWS EWU EWW EWT EWY EWZ.
- The same rule. Size 0.025% / daily volatility, at most a twentieth each. Cost 0.05%.

## C. Country leaders (trial 54)

- Reason: investors react slowly, so the strongest countries tend to stay ahead for some months.
- The same 20 funds. At each month end, hold the 5 with the best return over the past 12 months
  leaving out the last one. Equal weights. Traded at the next open. Cost 0.05%.
- Size: 6% / yearly volatility of the average of the 20 funds over 60 days, at most 1.

Compared with, by regression: the same sizes held every day (A, B); all available funds at the same total size (C).

## Pass marks, all after costs

| Stage | Period | Sharpe | Worst fall | Return beyond the comparison |
|---|---|---|---|---|
| First | A 2001, B and C 1998, to 2012 | 0.7 or more | 10% or less | positive, t of 2 or more |
| Second | 2013 to 2019 | 0.4 or more | 10% or less | positive |
| Final | 2020 to 2026-12-28 | above 0 | 10% or less | positive |

A rule that fails a stage stops there and its later periods stay unopened. No tuning.

A and B use the closing price both to decide and to trade. Live, the price would be read minutes
earlier. So a second version that buys and sells at the next open must also make money in every stage.

**Proven** means: passes all three stages, and over all its periods together there is a 95% or
better chance that it beats the best of 54 worthless rules (`deflated_sharpe_ratio`, with the spread
between worthless rules set to 1 / years). A pass without that is "promising" and earns a practice account.

**When to stop.** With 54 trials the luck bar needs a yearly Sharpe of about 4 / square root of years:
0.8 over 26 years, 1.1 over 14. If none of the three is proven, more searching over the same
prices raises that bar further, and I will say so instead of trying a fourth.

## Results, 2026-12-29

| Rule | Stage | Sharpe | A year | Worst fall | Beyond the comparison | At the next open | Verdict |
|---|---|---|---|---|---|---|---|
| A, weak close, US | First, 2001-2012 | 0.84 | +2.1% | 4.5% | +1.7% (t 2.6) | +1.1% | passed (already known) |
| A | Second, 2013-2019 | 0.24 | +0.6% | 5.8% | -0.7% (t -0.7) | +0.8% | **FAILED** |
| B, weak close, 20 countries | First, 1998-2012 | 2.20 | +3.5% | 2.1% | +3.0% (t 8.9) | -0.02% | **FAILED**: gone at the next open |
| C, country leaders | First, 1998-2012 | 0.59 | +4.3% | 24.4% | +0.7% (t 0.9) | (traded there) | **FAILED** |

- None is proven, none is promising. A's 2020-2026 period and the later periods of B and C were not opened.
- A worked before it was published in 2013 and faded after. Buying the same funds every day at the same size had a
  Sharpe of 1.07 in 2013-2019.
- B looks spectacular only if you can trade at the exact closing price that gives the signal. One
  explanation is that thinly traded funds print closes at the bid; that was not tested.
- After the first run, a fault that skipped trades in the first two days of data was fixed. No verdict
  changed. B's rerun differed by 0.01% a year and one trade, probably because Yahoo's prices were downloaded
  again. A's second stage was run only after the fix.
- Project trials so far: 54. As agreed above, the search over these prices stops here.
