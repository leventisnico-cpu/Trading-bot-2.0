# The team: ten agents, one strategy, one account

**Ended 2026-12-30 on Nico's order. The team now day trades, long and short: see DAY_RULES.md.** This file is the record of the old strategy.

**Changed on Nico's order, 2026-12-29: the team trades SPY and Bitcoin only.** The account was restarted that
evening before its first trade. What differs from the text below, decided before any replay of it:

- Markets: SPY and Bitcoin. Research reads each one from the 20-day direction of the other.
- Size: still 4% yearly movement a market, at most 20% of the account in SPY and 8% in Bitcoin. If both had the worst
  day of 2020-03-12 at once (-10% and -37%), the account would lose under 5%, a funded account's limit for one day.
- Loss brakes, taken from the risk office: half size after a 4% fall from the peak until it is back to 2%, everything
  off at 7%, and then only Nico restarts it. Decided when a UTC day ends, traded at the next open. Agents are compared
  without the brakes. The sizes and brakes were set before the first trade, to survive, not to improve a replay.
- Levels in force, the same for both markets: buy at a team score of +0.5 or more with 2 votes or more; sell at -0.2 or
  less, after at least 5 trading days' worth of hours (120 for Bitcoin, 35 for SPY). The emergency stop and the loss brakes can sell sooner. The
  +0.3 and 0 in the first table belong to the planner fired on 2026-12-29. (Clarified 2026-12-30, no rule changed.)
- Calendar, version 3 from 2026-12-30 (from Jake Schincariol's quant-os, on Nico's request; test in `research/quant_os`): the Fed
  window as before, plus holds written by `news.py`. A hold stops new buys only. It never sells, never buys, counts only from the
  moment it is written, and lasts at most 30 hours. Written when: (a) a US jobs or consumer price report is due, from 24 hours
  before to 1 hour after; (b) a market we do not hold scores +0.3 or more and the news, read at its source, shows a serious
  surprise of the last 3 days (exchange or protocol failure, regulator action, war, trading halt), or could not be checked.
  Holds are not tested on past prices, because past news cannot be read honestly. The usual firing rule judges it.
- Every part, the line-up, the costs, the firing rule and the go-live rule are the same.

Replayed once before the smaller sizes and the brakes, with at most half the account in each market: 2025 -0.5% (fall 4.3%; always holding the same sizes +3.8%), 2026 -2.1% (fall
4.1%; holding -1.6%). Both years together: 56 trades, SPY 15 of 25 won, +$102; Bitcoin 10 of 31 won, -$2,169 on
$100,000. **Not proven, and no better than holding.** Both years were already used, so nothing was changed because of this.
With the smaller sizes and brakes the same trades give -1.0% (fall 3.2%) and -1.8% (fall 3.3%); no brake was reached.
The practice account starts on 2026-12-30 00:00 UTC. The seven-market results below belong to the old team.

Written 2026-12-29, before any result was seen. Practice money only; no broker connection.

Nico wants an ecosystem, not a contest: the ten desk agents each do one part of every trade, and the
only score is what the shared account makes. Nobody has their own account. An agent is judged by one
question: does the team make more with it or without it?

## The strategy they build together

Seven markets: SPY, QQQ, IWM (the desk's), GLD, TLT, Bitcoin, Ether. Hourly prices. Long or cash,
because the desk's rules forbid shorts. No borrowing. Each finished hour, in every market:

| Agent | Part | Substitute, if it is fired |
|---|---|---|
| Scanner | Votes up after a close above the 20-day high, down after one below the 20-day low | Same over 10 days |
| Movers | After an hour that moved 3 times the normal, votes with the move for a day | Votes against it |
| Big money | Votes with 5 days of volume: more traded in rising or falling hours? | Where hours close inside their range, 5 days |
| Time machine | Finds the 25 past days most like today, votes for what came in the next 5 days | Votes against a 2-day move over 1.5 times normal |
| Analytics | Votes up when 5-day volatility is under its 60-day level, down when over | Up only if the 10-day move was smooth |
| Research | Votes with the 10-day direction of the related markets | Same over 20 days |
| Journal | Gives each voter more or less say (0 to 2) from its last 60 days | From its last 120 days |
| Calendar | No new trades from 24 hours before a Fed decision until 1 hour after | Easier entry in those 24 hours |
| Planner | Buys at a team score of +0.3 or more with 2 votes or more, sells at 0 or less. Size: 4% yearly movement a market, at most 1/7 of the account | Also scales the size with the score |
| Alerts | Sells at 3 normal days' movement below the best close since entry; then waits for a reset or 5 days | 2 normal days |

The score is the weighted average of the votes that are not zero, from -1 to +1.
Orders fill at the next hour's opening price. Cost: 0.05% of the amount traded for funds, 0.20% for coins.

## Replays, in this order

1. **2025.** The team, then the team without each agent. An agent whose absence earns more is fired and
   its substitute tried. The substitute stays only if the team earns more with it than with an empty
   seat; otherwise the seat stays empty. All changes are then made together.
2. **2026, opened once.** The rebuilt team, unchanged. It passes with a profit, a fall under 10% and a better
   Sharpe than always holding the same sizes. This is one team, but it counts as 11 to 21 tries on 2025, so 2025 proves nothing.
3. **New prices.** The practice account starts whatever 2026 says, because only new prices can settle it.

## Live: who gets fired

Checked weekly, on new prices only. Each agent has a shadow: the same team without it, from the same start.

- An agent is fired when the team is reliably better without it: t of -2 or lower on the daily
  difference, after 40 days. Its substitute takes over from the next hour; if that is used up, a new part
  is written down before it is tried, at most one per seat each week.
- One bad week fires nobody. Simulated over two years, this fires an agent that makes no difference about 15% of the time,
  and catches a steady heavy drag (Sharpe -2) about 90% of the time.
- The account stops for good at a 10% fall, the limit of a funded account.

## Going live

The team is proposed for real money only when it meets the go-live points in `boss/RULES.md`. For
point 1 the team needs t of 2 or more beyond always holding the same sizes, on new prices. The practice
account is judged on 2028-12-30. Nico decides.

## Results of the replays, 2026-12-29

On 2025 the first team made 0.2% after costs. What each agent added, and what followed:

| Agent | Added in 2025 | Decision |
|---|---|---|
| Analytics | +2.8% | Stays |
| Movers | +1.0% | Stays |
| Big money | +0.5% | Stays |
| Calendar | +0.2% | Stays |
| Journal | -0.03% | Fired, substitute hired (+1.6%) |
| Research | -0.4% | Fired, substitute hired (+0.2%) |
| Time machine | -1.1% | Fired, substitute worse too (-4.1%) |
| Alerts | -1.4% | Fired, substitute worse too (-3.0%) |
| Scanner | -3.5% | Fired, substitute worse too (-4.9%) |
| Planner | -3.6% | Fired, substitute worse too (-4.2%) |

None of these differences is reliable (all t between -1.1 and +1.1). The planner's comes partly from holding less in a rising year.

| | 2025 | 2026, opened once |
|---|---|---|
| Rebuilt team, four seats empty | +13.1%, fall 7.7% (chosen on this year) | **-7.1%, fall 11.1%: FAILED** |
| Always holding the same sizes | +14.2%, fall 14.8% | -8.4%, fall 17.5% |

The gain of 2025 was selection. The team is not proven.

## Hires for the four empty seats, 2026-12-29

Written before they were run on anything. Both years are used up, so they are judged on new prices only.
They answer the plain fault of both teams: 330 to 450 orders a year, each paying costs.

| Seat | New part (version 3) |
|---|---|
| Scanner | Votes with the 21-day and 63-day direction, half each |
| Time machine | Checks whether weekly moves carried on or turned around over the last 120 days, and votes for that |
| Planner | Buys at +0.5 or more, sells at -0.2 or less, holds at least 5 days. Size as the first planner |
| Alerts | A wide emergency stop: 5 normal days below the best close |

Run once on the used years after that, for the record: 2025 +4.9% (fall 7.0%), 2026 -5.1% (fall 8.5%, holding -8.4%).
Costs fell from 6.4% to 1.8% of the account in 2026. Still a losing year, and nothing here is proof.

## Practice account

`live.py`, $100,000, first hour 2026-12-30 00:00 UTC, records in `team/` of the project files. Run every
hour, with each order also placed in TradingView Paper Trading as a check on real fills; missed hours are worked out later from the same rules. The four older bots
were switched off on Nico's word: one team, SPY and Bitcoin only.

Known gaps: prices are Yahoo's, fund dividends are not counted, cash earns nothing, and orders are assumed
to fill at the opening price of the hour plus the cost above.
