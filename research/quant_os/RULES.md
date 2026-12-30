# Can Jake Schincariol's quant-os team help ours?

Written 2026-12-30, before any of his strategies was run on any price. Nico asked: "Analyze his team and add it to
ours to enhance the team's performance". Source: github.com/Jakeschincariol/quant-os, commit 8be2dc3, MIT licence,
read in full first: plain Python, no broker, its only network use is Yahoo prices.

## What is tested

His five strategies exactly as he published them (entries, stops, targets, days), on SPY and Bitcoin daily prices,
with our costs: 0.05% each way for SPY, 0.20% for Bitcoin. Nothing is adjusted. Also all five together, because he
sells them as one team. That is 6 more tries for the project, about 83 in total.

## The bar

1. **First part, up to 2019-12-31** (SPY from 1993, Bitcoin from 2014). Both markets together, in R (1R = what the
   trade risks): at least 20 trades, average above zero, and t of 2 or more *beyond holding*. Beyond holding means
   the trade's result minus what the same market made on average over the same number of days, because any buyer
   looks good in a rising market.
2. **Second part, from 2020-01-01**, opened once and only for what passed the first: average above zero and above holding.
3. His own two limits must also hold in the first part: a profit over all trades, and over its last three years.

What passes becomes a voter in the ten-agent team, in place of the voter it resembles, judged on new prices like every
agent. What fails does not trade, however good the story is. No strategy is changed and tried again.

His ways of working (checks, limits, news reading) promise no profit, so they are judged by reading: does our team lack it,
and can it only prevent trades, never add one?
