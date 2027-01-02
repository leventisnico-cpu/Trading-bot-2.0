# The 13 quant models: what each is for, and what the team may use it for

From Nico's reference document of 2027-01-01. For all ten agents, the morning note and the research team. Read it before quoting, proposing or testing any of these models.
Everything is judged for what the team really does: SPY only, entries from 9:30 to 10:30, out by 11:00 AM Toronto.

**The one thing to remember: none of the 13 tells us whether SPY goes up or down between 10:00 and 11:00. Several tell us how much it may move, how big to trade and how bad it can get. Those are in use.**

| # | Model | Question it answers | Who owns it | For our trades |
|---|---|---|---|---|
| 1 | Cointegration, pairs | Are two linked prices too far apart? | Scanner | **No.** Needs two markets. Same-day pairs of stocks failed 2005 to 2014: +0.8 bp a trade before costs |
| 2 | Ornstein-Uhlenbeck | How fast does a gap between prices close? | Scanner | **No.** It times pairs. Not fitted here, but fading SPY back to its average price (VWAP bands) failed |
| 3 | Monte Carlo | What range of results can the same rules give? | Time machine | **In use.** Every new entry goes through it first |
| 4 | Black-Scholes | What is an option worth, what movement does it imply? | Big money | **Partly.** We trade no options. The option market's expected movement reaches us through VIX |
| 5 | Heston | Same, when volatility itself moves | Big money | **No.** Needs daily option prices, which cost money |
| 6 | Merton jumps | How bad is a sudden jump? | Alerts | **Tested, no gain.** See below |
| 7 | Hidden Markov regimes | Is the market calm or wild? | Research | **Tested, fails as a switch.** Good description, see below |
| 8 | Kalman filter | What is the link between two prices right now? | Analytics | **No.** Its use is pairs. Not tested here; on one price it is a moving average, and those rules lost |
| 9 | GARCH(1,1) | How much will tomorrow move? | Time machine | **Tested, ours is better.** The idea behind it, size by expected movement, is in use |
| 10 | LSTM, transformers | Can a network see the next move? | Movers | **No.** Google's TimesFM lost to "the price stays the same" on SPY. We have not trained our own |
| 11 | Reinforcement learning | How to split a large order? | Planner | **No need.** About 260 shares cost around $10 in and out, so there is nothing to split |
| 12 | Boosted trees, meta-labeling | Which of our own trades should we skip? | Journal | **Tested, failed.** As an entry signal it had failed too |
| 13 | Kelly, mean-variance | How big? | Planner | **In use.** Kelly says 0 today, because the edge is not proven. Mean-variance needs several markets |

Calendar owns no model. Its job is the thing every model above misses: reports with a known time, such as the jobs report.

## What the team does with them on a trading day

1. **How much?** Take the expected movement from `team/quant.json` (HAR with VIX). Do not replace it with GARCH, a regime or a feeling.
2. **How big?** The size in `quant-desk/sizes.csv`. Nobody changes it by hand.
3. **How bad?** The 1-in-20 loss in `team/quant.json`.
4. **Which way?** Only the written entry rules decide. No model above may add, block or turn a trade.
5. **Was it good?** One day proves nothing. Count trades, costs included.

## The four tests (rules written first, in `RULES.md`; run once on 2027-01-02)

The 681 past big-size trades from 2020 to 2026, out by 11:00, in dollars on $190,000 after costs. These prices were used before, so even a pass would only have been a start.

**GARCH(1,1), Student-t. Failed.** Over 4,275 days since 2010 its error was 0.435 against 0.361 for ours, t -8.4 (t -7.5 on plain squared moves). Ours sees the day's high and low and the VIX; GARCH sees only closes.

**Hidden Markov regimes, two states. Failed as a switch.**

| | Calm state | Wild state | t of the difference |
|---|---|---|---|
| 2020 to 2023 | 236 trades, +$76 | 163 trades, +$8 | 0.83 |
| 2024 to 2026 | 238 trades, +$4 | 44 trades, +$39 | -0.27 |

The sign turned round and both differences are within luck. The model itself works: since 2010, days it called wild moved 2.3 times as much (1.83% against 0.81%). But our movement forecast already knew that; the regime added nothing to it (t -0.7).

**Trade filter (meta-labeling). Failed.** Learned only from earlier trades, tried on 481.

| | Kept | Skipped |
|---|---|---|
| Boosted trees | 346 trades, -$9 | 135 trades, +$46 |
| Straight line | 340 trades, +$6 | 141 trades, +$6 |

It skipped the better ones. With this few trades only a strong filter would show, so a weak one is not ruled out, but it could not be told from luck.

**Merton jumps. Failed.** The fit found almost no jumps, because the trades last at most an hour and never overnight. Its 1-in-100 loss was passed 4 times in 282 trades, the same as the plain normal curve (2.8 expected). It would matter if we ever held overnight or sold options.

**Monte Carlo in runs of 10 days**, as the document suggests: chance of a 6% fall within a year 47%, against 45% with days drawn one by one. So losing streaks do not hang together much, and the simpler figure stands. This is at the full 1.9 times every day, not at the newer movement-based size.

## Traps, one line each

- **Pairs:** a link that held for a year can simply end. **Regimes:** use only the chance known that day; the smoothed path has seen the future.
- **Filters and networks:** test on later trades only, and against a straight line. If the simple one does as well, there is nothing there.
- **Kelly:** put a hoped-for edge in and it tells you to bet far too much.
- **Any of them:** a new setting of a failed model is not a new idea. What would be new: other data (free), or enough new trades.
