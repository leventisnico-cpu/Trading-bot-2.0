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

## Result, 2026-12-30: none of the five passes

First part, both markets together, after our costs:

| Strategy | Trades | Average | Beyond holding | t beyond holding (needed 2) |
|---|---|---|---|---|
| Breakout | 138 | +0.36R | +0.15R | +1.3 |
| Long term | 12 | +0.55R | +0.17R | +0.4 (and too few trades) |
| Mean reversion | 90 | +0.08R | +0.01R | +0.1 (lost in its last three years) |
| Pullback | 214 | +0.13R | -0.05R | -0.7 |
| Liquidity sweep | 68 | +0.06R | -0.06R | -0.6 |
| All five | 522 | +0.18R | +0.01R | +0.3 |

They make money because SPY and Bitcoin rose. His backtest does not compare with holding, so it cannot show this. The one bright
spot is breakout on Bitcoin alone (59 trades, +0.54R beyond holding, t +2.7), but the bar was both markets together, it is the
best of ten results, and on SPY the same rule did worse than holding. It is not rescued here.
The second part (2020 on) stays closed for all five.

## What his team adds to ours

| His agent | Ours | Decision |
|---|---|---|
| Scan | Scanner | Already had his breakout idea (fired on 2025). If the scanner is fired on new prices, his breakout on Bitcoin is the first replacement to write down |
| News | Calendar knew only Fed dates | **Added:** `team/news.py`. Reads the news and can hold back a buy, never cause one |
| Backtest | Time machine, replays | Ours also subtracts holding and charges Bitcoin 0.20%, not 0.05% |
| Risk, 10,000 outcomes | Planner, size caps, loss brakes | Ours is tighter: both markets' worst day costs under 5% of the account |
| Execute | Alerts, TradingView paper account | Same job |
| Approval by the owner | Nico decides on real money | Same |
| Test that no strategy sees the future | `tests/test_team.py` | Same |

His risk agent refuses any strategy that lost money in its past test. By that limit it would refuse our team too: its replays
lost 1.0% in 2025 and 1.8% in 2026. That agrees with our own rule: practice money only until new prices prove it.
