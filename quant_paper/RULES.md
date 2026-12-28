# Practice book: trend and carry on futures

Fixed 2026-12-28, before the first trade. Practice money only: the code has no
broker connection and cannot place an order. Changing a rule ends this test and
starts a new one.

## Why

Trend and carry each failed a pass mark in `research/quant_futures` (pull request 8).
Half of each showed a Sharpe of 0.72 on 2001-2012, but that was one of 33 tries and
trend is known to have been weak in 2013-2024. Old prices cannot settle it any more, so
this book is judged only on closes after it started.

## Rules

- Account: $1,000,000 of practice money, profits not reinvested. Futures contracts are
  too large to spread $100,000 over 23 markets, so results are read in percent.
- Markets: the 27 of the research less DAX, FTSE100, BUND and GILT, which the price
  source does not carry. List, contract months and costs are in `markets.py`.
- Trend signal: average of the signs of the past 21, 63 and 252 day price changes.
- Carry signal: price held less the price of a later contract, per year, divided by
  yearly volatility, averaged over the days of the past year on which both traded (at
  least 40), limited to -1 to +1. The later contract is the same month a year on for
  metals, energy and farm goods, which removes seasons, and the next one in the cycle
  for shares, bonds and currencies.
- Size: each signal gets a book scaled to 10% yearly volatility with the past 252 days
  of changes. The position is half of each, rounded to whole contracts.
- Timing: decide on the close of the last trading day of a month and trade at the next
  day's close. The first decision uses the last full close before the start.
- Contracts roll on fixed calendar dates, at that day's close, paying both sides.
- Costs: half-spread plus commission per contract and side, as in the research.

## Known differences from the research

- The research averaged carry over a year of rolling pairs; expired contracts are not
  available here, so one pair is used.
- Where the contract held is younger than a year (mostly bonds), older changes come from
  the source's front-month series, which includes roll jumps.
- Yahoo Finance prices are unofficial and can be revised.

## How it is judged

- Updated weekly; every trading day is still marked one by one.
- After 6 and 12 months: does it run correctly, and are costs as assumed? No verdict.
- After 24 months at the earliest: Sharpe after costs at least 0.30 and worst fall no
  more than 15%. Even then the evidence is weak: at a true Sharpe of 0.5, proof takes
  about eleven years.
- Stop and call it failed if it falls 20% from its peak.
- The report also says whether a funded account would have been closed, using a 5% loss
  in a day and a fixed 10% total loss.

No funded account is bought on the strength of this book without Nico's decision.
