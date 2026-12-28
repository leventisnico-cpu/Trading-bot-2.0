# Multi-asset trend plus index dip-buying: rules fixed before the first run

Written 2026-12-28, before any result was computed. Do not edit after the run;
notes go in `RESULTS.md`.

## Hypothesis

1. **Trend.** Prices of currencies, share indexes, gold and oil keep moving in
   the direction of the last 1 to 12 months, because investors react slowly and
   hedgers pay to shed risk. This is the public core of managed-futures funds
   (Moskowitz, Ooi and Pedersen 2012; Hurst, Ooi and Pedersen).
2. **Dip-buying.** US index funds that close near the low of their day tend to
   rise the next day, because sellers who need liquidity pay for it (internal
   bar strength, published 2013).
3. The two earn at different times, so together they lose less.

## Markets

- Trend: EUR, GBP, JPY, AUD, CAD, CHF, NZD against USD; SPY, QQQ; gold (GLD);
  Brent oil; and, from 2018, GER40, JP225, UK100, HK50. A market joins once it
  has 253 daily returns.
- Dip-buying: SPY, QQQ, DIA, IWM.

These are proxies for the index, metal, oil and currency CFDs that funded-account
firms offer. Bonds are left out because those firms do not offer them.

## Trend rules

- Signal: average of the signs of the past 21, 63 and 252 day returns.
- Raw size: signal divided by the market's 60-day volatility.
- Scale: the whole book is scaled to 6% yearly volatility using the 252-day
  covariance of returns. Gross exposure is capped at 4 times equity.
- Decide on the last trading day of the month. Trade at the close of the next
  day, so the first day of profit is the second day of the month.

## Dip-buying rules

- Strength = (close - low) / (high - low). Buy when it is below 0.10.
- Buy at that close, sell at the next close. A signal on the next day renews it.
- Size: each fund risks 0.125% of equity per day at its 60-day volatility.
- The signal needs the closing price it trades at. Live, it would be read a few
  minutes earlier. The stricter variant buys at the next open instead.

## Costs

| | currencies | indexes | gold | oil |
|---|---|---|---|---|
| per side, basis points of value traded | 1.5 | 2 | 2.5 | 5 |

- Broker financing markup: 2.5% a year on the size of every open position, long
  or short.
- Cash rate: longs in indexes, gold and oil pay it, shorts receive it, using
  the yearly average US policy rate typed into `backtest.py`. Index longs are
  credited with dividends (SPY, DIA, IWM 1.8%; QQQ 0.7%; the four foreign
  indexes are treated as costing nothing beyond the markup).
- Currency interest differences are not modelled (no data here).

## Runs, counted

| | |
|---|---|
| P (primary) | trend + dip-buying, added together |
| D1 | trend alone |
| D2 | dip-buying alone |
| D3 | P with dip-buying at the next open |
| D4 | P with trading costs and markup doubled |

Only P can pass. D1 to D4 explain it. Earlier work in this project tried more
than 25 strategy variants, so the deflated Sharpe uses 30 trials.

## Periods

In-sample 2001-01-01 to 2012-12-31. Out-of-sample 2013-01-01 to 2023-12-31,
opened once and only if in-sample passes. Final holdout 2024-01-01 onward,
opened once and only if out-of-sample passes. Daily index prices for all three
periods were used by earlier tests of other rules, so they are not pristine.

## Pass marks

In-sample, all of:
- Sharpe after costs at least 0.40
- worst fall from a peak no more than 10%
- both halves (2001-2006, 2007-2012) make money

Out-of-sample, all of:
- Sharpe after costs at least 0.30
- worst fall no more than 10%
- D4 (doubled costs) makes money
- funded-account simulation: at least 60% of starts pass within 36 months, and
  at least 85% of passed accounts survive the next 12 months

Holdout: makes money and never breaks a loss limit.

## Funded-account simulation

$100,000; 10% then 5% targets; loses if equity closes 10% below the start (fixed
floor) or falls 5% in a day; no time limit. One start per month, daily closes.
Intraday lows are not seen, so real breaches would be somewhat more frequent.
The figures are those on The5ers' High Stakes page, read 2026-12-28. Its rule of
three days with at least 0.5% profit per step is not simulated.

If any mark is missed the verdict is NOT PROVEN and no parameter is changed.
