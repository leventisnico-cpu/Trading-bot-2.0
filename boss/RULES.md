# The boss: when the team may go live

Rewritten 2026-12-30, before the team's first day trade. Nico wants one team of ten specialists that day trades
only SPY and Bitcoin, long and short, on practice money, and then a funded account. The older rules, for separate
bots and trades held for days, are kept at the end as a record. They no longer apply.

These rules may not be changed because of how the team is doing.

## What counts

- Closed day trades on live prices, after costs, from `team/daytrades.csv`. Replays do not count: old prices can
  show that a rule fails, but this project has tried about 83 rules on them, so a good replay is often luck.
- A trade's result is in R: profit divided by `risk_usd`, the fixed risk set at entry. For version 3 that is the loss on one
  normal day's move, 0.25% of the account, not the loss at its emergency stop, which is about three times as much.
- The big-size practice account (`team/big/`) never counts, whatever it makes. Only `team/daytrades.csv` does.
- Only trades of the current version of the rules. Any change to entries, exits or size, a replaced agent
  included, is a new version and starts at zero. Otherwise we would keep the lucky trades and drop the rest.

## Checkpoints

The team is judged at 100, 200, 300 and 400 trades, and not in between. "t" is the average result divided by its
uncertainty, measured on daily totals.

| At | Passes | Is dropped |
|---|---|---|
| 100 trades | t at or above the bar | t of -1.5 or lower |
| 200 and 300 | t at or above the bar | average of zero or less |
| 400 | t at or above the bar | anything else |

The bar is 2.4 for the first version, 2.8 for the second and 3.2 for every later one. More tries mean more luck,
so each has to show more. A dropped version stops trading and the team writes a new one.

Simulated before the first trade, with a 1R stop, a 1.5R target and 5 trades a day, for the first version:

| True edge a trade | Passed by 100 | By 200 | By 400 | Dropped by 200 |
|---|---|---|---|---|
| -0.1R (loses) | 0% | 0% | 0% | 89% |
| 0 (no edge) | 1% | 2% | 3% | 54% |
| +0.1R | 7% | 15% | 29% | 14% |
| +0.2R | 23% | 48% | 82% | 2% |
| +0.3R | 50% | 85% | 99% | 0% |

So one month, about 100 trades at 5 a day, usually shows a very strong edge, and starts to expose a bad one.
It cannot confirm a small edge: +0.1R would need well over a thousand trades.

## Go live

The team is proposed for a funded account when all of these are true:

1. It passed a checkpoint.
2. Those trades cover at least 20 days.
3. A funded account would have survived them: no day down 4%, never 8% below the start.
4. Drawing its own days at random, it passes the firm's test at least 70% of the time.
5. At least 50 trades were really placed on TradingView in time, and with their real fills they still made
   money after costs. Trades worked out after the fact show an edge, not that we can catch it.
   A larger order opened at the same moment, on the same side, counts as placed: its fill prices are applied to the
   version's own number of shares. A trade with no such order does not count as placed.
6. It still makes money with the firm's own costs, and the firm has confirmed in writing that it allows our bot.

Then Nico decides. Paying a firm, connecting an account and going live are never automatic. The limits in points
3 and 4 are those reported for The5ers High Stakes, $100K: 4% a day, 8% in total from the starting balance, targets
of 10% and then 5%. They were set before the first day trade and must be confirmed with the firm before paying.
The firm also counts open losses in its daily limit, which closed trades alone do not show.

**Passing a firm's test is not proof.** In the same simulation, risking 0.25% to 0.5% a trade, a team with no edge
at all passes about 1 time in 4 by luck, and one that loses 0.1R a trade less than 1 time in 100. So the test is not a
substitute for point 1.

The practice account also stops at once at its own loss limit (`team/RULES.md`), whatever the checkpoint. That limit
should sit inside the firm's 8%.

**What this means for version 3** (written 2026-12-30, before its first trade). It trades about once a day, so 100
trades take about half a year, not a month. If its edge is what version 2 showed on 2005-2023 (t 3.15 over 4,221
trades), it passes within 400 trades about 1 time in 25 and is dropped about 1 time in 4. At its size it made about
1.3% a year there, so the firm's first target of 10% would take years. A bigger size does not help: its largest
fall was already 5.0%, against the firm's 8%.

---

# Record: the rules of 2026-12-29, no longer in use

Written 2026-12-29, before any scheduled bot had a live result, so no rule was fitted to one. The
past tests were known. Nico asked for this: fire whoever ruins the chance of profit, replace them
with a better one, and keep trading on practice money until the system can go live.

These rules may not be changed because of how a bot is doing. "t" is the average result divided
by its uncertainty: near 0 is luck, below -2.5 is a reliable loser.

### Only the ten-agent team, from the evening of 2026-12-29

**This replaces the line-up and the hiring below.** Nico wants one team of ten specialists trading only SPY and
Bitcoin, not separate bots. TJR, futures, crypto trend and the credit warning were switched off on Nico's word, not for
their results. They are not to be restarted or replaced, and the Hire rules are no longer used.

The team trades one practice account (`team/RULES.md`). This review judges that account as a whole, with
Fire rules 2 and 3 and the four go-live points. Its agents are fired and replaced by the team's own rules.
The team has not passed its past test, so it needs go-live point 1 on new prices.

### Fire

A bot is fired when any of these is true:

1. **Known loser.** The exact version it runs lost on past prices after costs, with t of -2.5 or lower.
2. **Live loser.** Its practice results reach t of -2.5 or lower, counted only after 60 trading days, or
   40 trades for a bot judged by the trade.
3. **Own limit.** It reaches the loss limit or fails the final judgement in its own rules.

Nothing else fires a bot. A bad week does not: swapping bots after short losing runs only picks whoever
was lucky last. Checked every week for two years, rule 2 wrongly fires a bot with no edge about 1 time in 20
and catches a steady heavy loser (Sharpe -2) about 3 times in 4. Simulated before the rule was set.

Nico chose personally to run TJR, so firing it needs Nico's word.

### Hire

A seat that opens goes to one candidate, and only from rules already written and tested here:

- made money after costs in its first test, with t of 2 or more, and fell 10% at most;
- has not failed a later test;
- can be traded at prices that exist after its signal;
- among those, the largest t beyond simply holding the same market.

If nobody qualifies, the seat stays empty. No new search over old prices to fill it: the project has
tried 54 rules on them, and the best of many tries looks good by luck.

### Go live

A bot is ready to be proposed for real money only when all of these are true:

1. It passed every stage of its past test, or its practice results beat its comparison with t of 2 or more.
2. It passed the judgement in its own rules, on the date set there.
3. A funded account would have survived: no day down 5%, never 10% below the start.
4. Its records add up, and its last 60 scheduled runs all happened.

Then Nico decides. Going live, connecting a broker and paying a firm are never automatic.

### Decisions, 2026-12-29

| Bot | Past test, version running | Decision |
|---|---|---|
| Day trader, as shipped | -0.11R a trade, t -3.8 | **Fired**, rule 1 |
| Day trader, busy stocks | -0.19R a trade, t -3.9 | **Fired**, rule 1 |
| TJR on TradingView | -0.23R a trade, 95% interval -0.56 to +0.11 | Stays. Losing, but not reliably so |
| Trend and carry futures | Trend passed 2001-2012, then Sharpe 0.27; carry 0.28 | Stays. Weak, not a loser |
| Crypto trend | Passed all three stages, weakly | Stays. The only one that has met go-live point 1 |
| **Credit warning** | Sharpe 0.68 over 1994-2012, worst fall 8.2% | **Hired**, one seat |

The two day traders were fired before their first session, so their 250-trade test was never started.

Candidates looked at for the open seats:

| Candidate | First test | Beyond holding the market | Outcome |
|---|---|---|---|
| Credit warning | t 3.0, fall 8.2% | t 1.3 | Hired |
| Volatility insurance | t 2.8, fall 5.5% | t 0.5 | Next in line |
| Weak close, US funds | passed | t 2.6 | Out: failed 2013-2019 |
| Weak close, country funds | passed at the close only | - | Out: nothing left at the next open |
| Country leaders, index dip, turn of the month | - | - | Out: fall over 10%, or t below 2 |

The credit warning **failed its own pass marks**, narrowly (Sharpe 0.68 against 0.70, t 1.3 against 2). It
is the best of what is left, not a proven strategy. It gets practice money only, and must meet go-live point 1 on
new prices. The second seat stays empty: volatility insurance and the credit warning both mostly earn what
the stock market earns, so adding it would double one bet.

### Credit warning practice account

`credit_book.py`, $100,000 of practice money, first trading day 2026-12-30. Rules exactly as idea B in
`research/lessons/RULES.md`: SPY or cash, traded at the next open, 0.05% cost. Stops for good at a 10% fall.
Judged once, after 24 months: a profit, a worst fall under 10%, and ahead of always holding the same size.
