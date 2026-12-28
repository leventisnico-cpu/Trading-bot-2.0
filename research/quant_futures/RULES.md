# Trend-following on futures: rules fixed before the first run

Written 2026-12-28, before any result was computed. Only file dates, contract
sizes and costs were looked at. Do not edit after the run; notes go in
`RESULTS.md`.

## Hypothesis

Prices of futures keep moving in the direction of the last 1 to 12 months.
This is the public core of trend funds (Moskowitz, Ooi and Pedersen 2012;
Hurst, Ooi and Pedersen). `research/quant` tested it on CFD-style markets with
no bonds and a 2.5% financing markup, and it failed. Two things differ here, and
both come from the venue and not from tuning: futures carry no markup, and
bonds are included. The signal is unchanged.

## Data

Futures prices published with pysystemtrade
(github.com/robcarver17/pysystemtrade, `data/futures`), 1970s to 2024-03-28.
Back-adjusted prices give the daily change; the price of the contract held gives
its value; the contract column gives roll dates. The last price of each weekday
is used.

## Markets (27)

- Shares: SP500_micro, NASDAQ_micro, DAX, FTSE100
- Bonds: US5, US10, US20, BUND, GILT
- Currencies: EUR, GBP, JPY, AUD, CAD, CHF, MXP
- Metals and energy: GOLD_micro, SILVER, COPPER, CRUDE_W_mini, GAS_US, HEATOIL
- Farm goods: CORN, SOYBEAN, WHEAT, LIVECOW, SUGAR11

Chosen for liquidity and long history. A market joins once it has 252 daily
changes. It is not confirmed that Darwinex Zero offers all of them.

## Rules

- Signal: average of the signs of the past 21, 63 and 252 day price changes.
- Raw size: equal risk per market, using 60-day volatility.
- Scale: the whole book is scaled to 10% yearly volatility on $1,000,000 using
  the 252-day covariance. Profits are not reinvested.
- Contracts are rounded to whole numbers.
- Decide on the last trading day of the month, trade at the next day's close,
  first profit the day after.

## Costs

Per contract and side: the dataset's half-spread plus its commission. Each roll
costs two sides. These are recent costs, so early years are flattered; run D2
doubles them.

## Runs, counted

| | |
|---|---|
| P (primary) | the rules above |
| D1 | P without rounding to whole contracts |
| D2 | P with doubled costs |

Only P can pass. The deflated Sharpe uses 31 trials (30 earlier).

## Periods

In-sample 2001-01-01 to 2012-12-31. Out-of-sample 2013-01-01 to 2024-03-28,
opened once and only if in-sample passes. The literature already covers most of
the first period, so the second is the real test.

## Pass marks

In-sample, all of: Sharpe after costs at least 0.50; worst fall no more than 20%
of the starting $1,000,000; both halves (2001-2006, 2007-2012) make money; at least
three of the five groups make money.

Out-of-sample, all of: Sharpe after costs at least 0.30; worst fall no more than
20%; D2 makes money.

If any mark is missed the verdict is NOT PROVEN and no parameter is changed.
