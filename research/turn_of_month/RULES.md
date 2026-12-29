# Turn of the month on US indexes: rules fixed before the first run

Written 2026-12-28, before any result was computed. Do not edit after the run.

## Hypothesis

US shares earn much of their return on the last trading day of the month and the
first three of the next (McConnell and Xu, Financial Analysts Journal, 2008).
Salaries, pensions and fund flows arrive on fixed dates, and those buyers do not
wait for a better price. No earlier test in either repository, or in the thirteen
on the PC, used the calendar.

## Rules

- Markets: SPY and QQQ, standing in for the US500 and US100 CFDs.
- Buy at the close of the second-to-last trading day of the month. Sell at the
  close of the third trading day of the next month. Long only.
- Size: each index risks 0.35% of equity per day at its 60-day volatility, fixed
  when bought, and no more than 1.5 times equity each.

## Costs

As in `research/quant`: 2 basis points a side, 2.5% yearly financing markup plus the
cash rate less dividends for every day held.

## Runs, counted

P (primary) as above; D1 the same size held on every other day instead, to show
whether the calendar matters; D2 doubled costs. Only P can pass. Trial count
for the deflated Sharpe: 33.

## Periods

In-sample 2001-01-01 to 2012-12-31. Out-of-sample 2013-01-01 to 2023-12-31, opened
once and only if in-sample passes. Holdout 2024-01-01 onward, opened once and only
if out-of-sample passes. The published sample ends in 2005.

## Pass marks

In-sample, all of: Sharpe after costs at least 0.50; worst fall no more than 10%;
both halves (2001-2006, 2007-2012) make money; average return per day held is higher
than in D1.

Out-of-sample, all of: Sharpe after costs at least 0.30; worst fall no more than
10%; D2 makes money; average return per day held is higher than in D1.

Holdout: makes money and never breaks a 5% daily or 10% total loss limit.

A pass approves this only as one part of a book. It trades too rarely to reach a
10% target alone, so an account would still need the combined book to pass.
If any mark is missed the verdict is NOT PROVEN and no parameter is changed.
