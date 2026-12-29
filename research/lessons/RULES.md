# Two strategies built on the JPMorgan lessons

Written 2026-12-29 before any result was seen. Trials 39 and 40 of the project.

**What comes from where.** JPMorgan's Python course and Jane Street's Socratic tutor contain no
trading strategy. From JPMorgan come the two measurements: the expected move (lesson 2, straddle
pricing, 0.8 x volatility x square root of time) and the link between credit and stock
risk, measured on changes rather than levels (lesson 7). From Jane Street comes only the method:
predict first, then check, and be strict. The trading rules themselves come from published market
research and our own earlier work: buying after outsized falls, and credit as a stock market warning.

## A. Expected-move dip

- Reason: after a fall bigger than options had priced in, sellers in a hurry pay whoever buys.
- SPY with VIX, and QQQ with VXN from 2001-02 on. Half the account each. Long or cash.
- Expected move for today = 0.798 x yesterday's index / 100 / square root of 252.
- Signal: today's close-to-close fall is larger than that. Hold 5 trading days from the last signal.
- Size of each half: 10% / (index / 100), at most 1.

## B. Credit warning

- Reason: lenders to weak companies see trouble early, so stocks are safer to hold while
  high-yield bonds are beating government bonds.
- Hold SPY or cash. Signal at each close: the share of the past 21, 63 and 252 day changes in
  high-yield (VWEHX) over government (VFITX) total return that are positive.
- Size: signal x (6% / yearly volatility of SPY over the past 60 days), at most 1.

Both trade at the next open, when the position is off by more than a fifth. Cost 0.05% of the
amount traded. Cash earns nothing. Compared with the same sizing, always long, by regression.

## Pass marks, all after costs

| Stage | Period | Sharpe | Worst fall | Return beyond the comparison |
|---|---|---|---|---|
| First | 1994-01 to 2012-12 | 0.7 or more | 10% or less | positive, t of 2 or more |
| Second | 2013-01 to 2019-12 | 0.4 or more | 10% or less | positive |
| Final | 2020-01 to 2026-12-28 | above 0 | 10% or less | reported |

An idea that fails a stage stops there and its later periods stay unopened. No tuning.
A pass earns a practice account, not real money.

Known weaknesses: this market history is well known, to the researchers and to the AI that wrote
this. A resembles the index dip-buying already tested inside test 1, which was not proven.
VIX against SPY moves had been looked at up to 2017 before writing this, without any returns after signals.

## Results, 2026-12-29

| Idea | Stage | Sharpe | A year | Worst fall | Beyond the comparison | Verdict |
|---|---|---|---|---|---|---|
| A, expected-move dip | First, 1994-2012 | 0.32 | +1.6% | 17.8% | -0.3% (t -0.4) | **FAILED** every mark |
| B, credit warning | First, 1994-2012 | 0.68 | +2.8% | 8.2% | +0.8% (t 1.3) | **FAILED** on Sharpe and on t |

- A was mostly stock market risk: always holding the same size had a Sharpe of 0.45.
- B stayed inside the fall limit, but always holding the same size had a Sharpe of 0.61, so the
  credit signal added little, and that little is within the reach of luck.
- The 2013-2019 and 2020-2026 periods were not opened for either. Do not tune them.
