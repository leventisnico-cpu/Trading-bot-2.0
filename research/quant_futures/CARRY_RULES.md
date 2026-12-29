# Carry on futures: rules fixed before the first run

Written 2026-12-28, after the trend test failed out of sample and before any
carry result was computed. Do not edit after the run.

## Hypothesis

A futures contract that is cheaper than the nearer one pays its holder as time
passes, if prices stand still. Koijen, Moskowitz, Pedersen and Vrugt found that
buying high-carry and selling low-carry markets earned money in every asset
class. The payer is a hedger or a borrower who wants to shed risk. This is a
different family from trend, not a repair of it.

## Rules

- Carry = (price held - price of the other contract) / years between the two
  expiries, as a share of yearly volatility of the price.
- Signal: the average carry over the past 252 days, limited to -1 to +1. A full
  year is averaged because gas and farm prices have seasons.
- Markets, sizing, 10% volatility target, whole contracts, monthly trading,
  timing, costs, periods and pass marks are exactly those in `RULES.md`.
  A market joins after 252 daily changes and 200 carry readings in that year.

## Runs, counted

P (primary) carry alone; D2 doubled costs; D3 half carry, half trend. Only P can
pass. D3 is information only, because the trend result is already known.
Trial count for the deflated Sharpe: 32.

This is the last strategy tested on these data in this round, whatever it shows.
