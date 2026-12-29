# The risk office: one account over all the bots

Written 2026-12-29, before the shared account had a result. Practice money only; no broker connection.

Until now each bot had its own account and its own loss limit, and nothing looked at them together. A
fund does: one book, one risk limit, capital handed out by evidence, and a risk desk that can cut
everyone at once. `risk.py` does that. It never changes a bot, its records or its rules, so their tests
stay valid. It runs a separate **shared account of $100,000**, the size of the funded account Nico wants,
that holds a share of each bot. The rules below may not be changed because of results.

## Capital

| Bot | Share of its own account's percent result | Its design risk a year | Adds about | Why |
|---|---|---|---|---|
| Crypto trend | 1/2 | 8% | 4% | Passed every past test: full share |
| Credit warning | 1/3 | 6% | 2% | Failed narrowly: half share |
| Trend and carry futures | 1/5 | 10% | 2% | Weak evidence: half share |
| TJR on TradingView | 0 | - | 0 | Lost on past prices (-0.23R a trade) |

TJR keeps trading its own account. It is considered for a half share once 40 trades average above zero. A bot that
reaches its own loss limit drops to zero. A bot the boss fires or hires changes this table on that day, in a pull request.

## The dial

One number from 0 to 1 multiplies every share. It is decided after the close and applies from the next
weekday. It is the smaller of the two parts below, rounded down to a tenth.

**Limits**, measured on what the bots will hold next, with every share at full size. If one is broken the dial
shrinks the whole account until it fits.

| Measure | Limit |
|---|---|
| Expected movement a year (the higher of the last 60 and 252 days) | 6% |
| Worst single day of the past, replayed on today's positions | 3% |
| Worst crash of the past, replayed on today's positions | 5% |
| Every market group having its worst five days at the same time | 7% |

**Brakes**, on the fall of the shared account from its peak:

- 4% down: half size, until the fall is back to 2%.
- 7% down: everything off. Only Nico can restart it.

If a bot's records or prices are too old, the dial may fall but not rise.

A funded account closes at 5% in a day or 10% in total, so the limits sit well inside that. Simulated
before they were set (4,000 two-year runs, fat-tailed days, one day of delay), chance of ever being 10% below the start:

| True Sharpe | Movement a year | No brakes | With brakes | Average result without, with |
|---|---|---|---|---|
| 0 | 5% | 12.7% | 0.3% | 0.0%, +0.1% |
| 0 | 8% | 33.4% | 0.5% | +0.2%, +0.3% |
| 0.5 | 5% | 4.2% | 0.2% | +5.0%, +4.1% |
| 0.5 | 8% | 14.2% | 0.4% | +8.8%, +5.4% |

The brakes keep the account alive. They do not create profit, and they cost some when the bots are good.

## Records, in `fund/` of the project files

- `decisions.csv`: the dial, once a day, never rewritten.
- `days.csv`: the shared account by weekday, with what each bot added. Worked out again each run from the bots'
  own records and the decisions. `fixed_equity` is the same account with the dial always at 1.
- `report.json`: the newest full picture.

## How it is judged

Once, on 2028-12-30: a profit, a worst fall under 7%, and a smaller worst fall than `fixed_equity`.

## Known gaps

- Futures at 1/5 of a tenth-size account are fractions of a contract. A real $100,000 account would need
  smaller instruments (CFDs or small lots), at higher cost.
- The futures bot records once a week. Days in between are estimated from its positions and marked `estimated`.
- Changing the dial costs 0.10% of the amount traded. The bots' own costs are already in their results.
- A changed dial is assumed to work from the previous close. The stock part would really trade at the next open.
- Futures history includes jumps where contracts change; one-day moves are capped at 25%. Crashes before crypto had
  prices use a 40% crypto fall.
- Open TJR trades and the SPY shares held by another routine in the same TradingView account are not counted.
- The replays use past market prices on today's positions. They do not show what any bot earned in its unopened periods.

## Where the system stands against a quant fund, 2026-12-29

| What a fund has | Here | State |
|---|---|---|
| Research discipline: rules first, count every try, untouched periods | `research/`, 54 tries counted | Done |
| Hiring and firing of strategies by fixed rules | `boss/` | Done |
| One book, central risk limits, stress tests | `fund/` | New |
| Capital handed out by evidence, brakes on losses | `fund/` | New |
| Result split by strategy | `fund/days.csv` | New |
| Many independent sources of profit | Three weak or unproven bots | **Biggest gap left** |
| Real fills compared with assumed costs | Only TJR trades at a broker screen | Open |
| Speed, staff, cheap borrowing, private data | - | Not copyable |

First reading, before the first day: at full dial the shared account is expected to move 2.5% a year, and its worst
replayed crash is 2.2%. The futures bot supplies 59% of that risk, and over half of its own risk is one bet: that the US
dollar rises (currency positions worth 124% of its account, net). This is reported, not changed, because its rules are frozen.
