# Results (run once, 2026-12-30)

**No rule passed. Nothing here should trade.** Rules were committed before the run and not changed after it.

| Rule | Trades | Won | Average per trade | t | Per year | Largest fall |
|---|---|---|---|---|---|---|
| A snap-back, 2004-2014 | 589 | 49% | -0.09R | -2.5 | -2.4% | 24% |
| A snap-back, 2015-2026 | 592 | 54% | -0.01R | -0.4 | -0.4% | 13% |
| B breakout USDJPY, 2024-03 to 2025-07 | 346 | 32% | -0.03R | -0.4 | -5.0% | 12% |
| B breakout USDJPY, 2025-08 to 2026-12 | 340 | 28% | -0.15R | -1.7 | -16.7% | 27% |

The side checks of B also lost: EURUSD t -1.0, GBPUSD t -1.1.

**C, a copy of the layering.** All 290 closed groups won and every closed-trade month was green, and the
account was wiped out in September 2008. Started fresh each quarter since 2010 and run for two years (60 starts):
median gain 26%, 1 in 5 ended lower, 58 of 60 fell 30% or more on the way, 2 were wiped out. Our copy falls
harder than Tasman's own account did in 2026, so it shows the shape of the risk, not that account's odds.

**What the leaders' pages show** (`leaders.csv`, `trader_check.py`)
- The site's calendar counts closed trades only. Eclipse fell 39% with no red month in 72.
- 8 of the 10 leaders sit under one profile. That profile has 19 more public accounts that are not on the
  signals list (`unlisted_same_profile.csv`); 10 of them lost money, three of those about half or more
  (Alpha Breakout, Baltic Breakout, Platinum Pulse).
- Yen Vector is the only leader whose losses are visible: 6 red months in 21, equity above balance.
  Monthly t is about 2.7, on a record of 21 months picked from a list of winners. Rule B was our guess at its
  method from its trade list and does not reproduce it.

Limits: Yahoo prices, which are rough before 2010; hourly prices only from March 2024; overnight interest left
out; the leaders' exact entry rules are not published.
