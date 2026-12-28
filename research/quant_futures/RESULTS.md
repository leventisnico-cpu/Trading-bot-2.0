# Trend-following on futures: results

## In-sample, 2001-2012: passed (rules committed first, `8b172bf`)

Sharpe 0.82, worst fall 16.8%, both halves and all five groups made money.
This was written before the out-of-sample period was opened.

## Out-of-sample, 2013 to March 2024: failed. Verdict: NOT PROVEN

Opened once. No rule was changed.

| pass mark | needed | got | |
|---|---|---|---|
| Sharpe after costs | 0.30 | 0.27 | missed |
| worst fall | 20% or less | 46.8% | missed |
| doubled costs make money | yes | +2.4% a year | met |

| | 2001-2012 | 2013-2024 |
|---|---|---|
| return a year | 9.3% | 3.2% |
| Sharpe | 0.82 | 0.27 |
| 95% range for the Sharpe | 0.24 to 1.42 | -0.37 to 0.87 |
| worst fall | 16.8% | 46.8% |

It lost money in five years running, 2015 to 2019. The first period is the one the
published research was written on, so its strong result was partly known ahead.

## Carry, in-sample 2001-2012: failed. Verdict: NOT PROVEN

Rules in `CARRY_RULES.md`, committed first in `ec97237`. 2013 onward was not
opened for carry.

| pass mark | needed | got | |
|---|---|---|---|
| Sharpe after costs | 0.50 | 0.28 | missed |
| worst fall | 20% or less | 63.9% | missed |
| both halves make money | yes | 2007-2012 lost 18% in total | missed |
| groups that make money | 3 of 5 | 3 of 5 | met |

Half carry and half trend showed a Sharpe of 0.72 in this period. It was listed as
information only and cannot pass. It was not run on 2013-2024.

## Limits

- Costs are recent figures applied to every year. Doubling them does not change
  any verdict.
- Returns are on a fixed $1,000,000 and leave out interest on cash.
- Correlations are measured over one year, so the book can be larger than intended
  just before a shift.
- Prices end in March 2024. Trend funds have reported gains in 2026, which this
  test cannot see.

## Reproduce

`python research/quant_futures/backtest.py PYSYSTEMTRADE/data/futures {is,oos}`, and
add `carry` for the carry rules (`is` only; its later period stays closed). The data
belongs to pysystemtrade and is not copied here.
