# Two ideas in markets this project has not tested

Written 2026-12-29 before any result was seen. About 36 trials came before these two, all in
stock indexes, futures, or single stocks. These use different sources of return.

## A. Volatility insurance

Investors overpay for protection against market falls, so selling it earns a premium, with rare
violent losses. Instrument: SVXY, a listed fund that is short VIX futures.

- After each close: if VIX is below VIX3M (calm: near-term fear is cheaper), hold; otherwise cash.
- Trade at the next day's open.
- Size: 8% of the account in short-VIX exposure, so that even a total wipeout of the fund costs
  about 8%. SVXY moved from -1x to -0.5x on 2018-02-28; the holding is doubled from then.
- Reset to 8% when it drifts by more than a fifth, or on a new signal.
- Cost: 0.05% of the amount traded.
- Compared with: SPY, to check it is not just stock market risk in disguise.
- Periods: first test 2011-10 to 2017-12, second 2018-01 to 2023-12, final 2024-01 to 2026-12-28.

## B. Crypto trend

- BTC and ETH, half of the risk each. Long or cash, never short.
- Signal at each daily close: the share of the past 21, 63 and 252 day changes that are positive.
  These are the lengths the project already uses for futures; they were not chosen for crypto.
- Size: signal x (4% / yearly volatility over the past 60 days), at most 50% of the account each.
- Trade when the target moves by more than a fifth of the holding, or to or from zero.
- Cost: 0.20% of the amount traded. Holding coins or a fund, not a CFD with daily financing.
- Compared with: the same sizing, always long, to check that the trend signal itself helps.
- Periods: first test 2015-10 to 2019-12, second 2020-01 to 2023-12, final 2024-01 to 2026-12-28.

## Pass marks, all after costs

| Stage | Sharpe | Worst fall | Return beyond the comparison |
|---|---|---|---|
| First | 0.7 or more | 10% or less | positive, t of 1.65 or more |
| Second | 0.4 or more | 10% or less | positive |
| Final | above 0 | 10% or less | reported |

An idea that fails a stage stops there and its later periods stay unopened. No tuning.
A pass earns a practice account, not real money.
