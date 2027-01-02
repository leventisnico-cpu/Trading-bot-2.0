# A stronger entry signal: results, 2026-12-31

> The next round (learned entries, volume, deciding before the open) is in NEXT_RULES.md. It closed the lead "I".

**Nothing passed that the team can trade now.** One lead, I, is worth recording on new days.

## Many stocks: sharper gap fades
After costs, 5% of the account a stock, at most 100% together, in at the open, out at the close:

| | S&P 500 2005-2021 (used before), 5 bp | Other stocks 2015-2026 (never opened), 10 bp, needs t 2.5 | S&P 500 2022-2026, 5 bp, needs t 2 | Same, 10 bp |
|---|---|---|---|---|
| X, today's practice rule | t 14.5 | t 1.12 | t 1.38 | t -0.35 |
| V, X when VIX is 20 or more | t 10.8 | t 1.81 | t 1.65 | t 0.73 |
| **I, gap measured against the stock's industry** | t 18.6 | **t 4.12, +11.5% a year** | **t 2.32, +8.8% a year, largest fall 14%** | t -0.10 |
| VI, both (the main one) | t 13.9 | t 2.94 | t 1.70, missed | t 0.27 |

The main rule VI failed. I met its written mark, with shorts above zero in both, but then failed the entry check:

| S&P 500, before costs | X | I |
|---|---|---|
| Last 60 days: 9:30 to 15:55 | +30.9 bp | +4.4 bp |
| Last 60 days: 9:35 to 15:55 | +27.0 bp | **-2.3 bp** |
| Last 730 days: 9:30 to 15:30 | +9.9 bp | +5.8 bp |
| Last 730 days: 10:30 to 15:30 | +4.5 bp | **-1.9 bp** |

All of I's gain comes before 10:30, and in the last 60 days in the first five minutes (6.6 bp a trade, t 2.7 on the account).
So it is only worth something to an order filled in the opening auction itself, or the free opening price is not one a trader gets.
These two cannot be told apart with free prices. Sixty days is short, but the 730-day table points the same way.
Entry from 9:35 to 11:00 only: X +4.6 bp, I -0.1 bp before costs, so the 11:00 exit does not help here.
The practice rule X also earns over half of its gain before 10:30 (5.4 of 9.9 bp).

Costs are the second problem. Outside work on large stocks found half a spread of about 3.9 bp on average, so about 8 bp to get in and out
with normal orders. Every rule here is near zero at that cost since 2022.

## SPY signals from other markets, 2005-2021, needed t 2.5
| | Trades | After costs | t |
|---|---|---|---|
| A volatility fund | 485 | -3.0 bp | -0.64 |
| B high-yield bonds | 550 | +6.8 bp | 1.22 |
| C average stock's gap | 789 | +3.5 bp | 0.71 |
| D go with the gap on jobs and inflation days | 151 | +6.0 bp | 0.82 |

All failed. 2022-2026 was not opened for them. RSP leading SPY (10:30 to 11:30 screen, 285 trades): -3.6 bp, t -1.9, failed.

## How related are they? (daily results, 2022-2026)
- X and I: 0.72. X and V: 0.67. They are one idea, not three.
- Any gap fade and the team's SPY entries: between -0.07 and 0.03, so unrelated.
- The team's two SPY entries with each other: 0.46.
- The SPY signals A to D are nearly unrelated to everything (2020-2021), but unrelated signals without an edge add nothing.

## What happens next
`daily.py` records I every day at both prices, no orders. If after 125 days the opening price is still far better than 9:35,
the next question is a broker with opening-auction orders. If I at 9:35 is not above 5 bp a trade by then, drop it.
Do not tune any of this on old prices. Tries in the project: about 208.

Weak points: failed companies are missing from both stock lists (hence the look at the shorts), the lists are recent ones used for the whole
period, dividends are not taken out of the gap, and real opening costs are not measured.

# Monte Carlo (standing step for every signal, asked by Nico on 2026-12-31)
Daily results 2022-2026 after costs, no-trade days included, drawn in runs of 10 days on average so streaks survive. Up to 100% of the account.

| | Typical year | Bad year (1 in 20) | Losing year | 6% fall within a year | +10% before -8% |
|---|---|---|---|---|---|
| I at the open, 5 bp | +8.6% | -6.5% | 18% | 65% | 83% |
| I at the open, 8 bp (closer to outside spread figures) | +3.1% | -12.0% | 37% | 81% | 61% |
| I at the open, 10 bp | -0.6% | -15.8% | 53% | 89% | 42% |
| I at 10:30, 5 bp (last 730 days) | -8.3% | -18.2% | 90% | 91% | 2% |
| X, today's practice rule, at the open, 5 bp | +6.8% | -13.4% | 29% | 89% | 66% |
| I at the open, 5 bp, half size | +4.3% | -3.2% | 18% | 10% | 96% |
| I with its average taken out (no edge) | -0.2% | -15.3% | 51% | 88% | 44% |

A Monte Carlo reshuffles the past. It shows how rough the ride is if the past average is true, and cannot show that it is true.
For 9:35 there are only 60 days, too few to draw from.

# Seven strategies from Nico's images
**None can be used.** Four do not fit day trading with free data (merger, convertible, capital structure, volatility arbitrage). The other three were tested:

| | Result after costs | Verdict |
|---|---|---|
| P pairs trading, 2005-2014 | 51,332 positions, +0.8 bp each before costs, t -8.3 at 5 bp | failed, later years not opened |
| S statistical arbitrage, 2005-2014 | 196,045 positions, +0.8 bp each before costs, t -8.1 at 5 bp | failed, later years not opened |
| R buy index additions on the last day before joining, 2010-2026 | 253 trades, -51 bp each, 43% won, t -2.9 | failed; since 2018 -55 bp, t -1.5 |

Over one day pairs and statistical arbitrage move almost nothing back; the published versions hold for days or weeks.
R lost, so the opposite (short the joining stock that day) looks good on these prices: about +31 bp a trade after 10 bp of costs. That was seen
afterwards, so it proves nothing (a later check on Nasdaq 100 additions lost 76 bp a trade, see JOINING_RULES.md). Prices were found for 253 of 330 additions, and the list
(a public snapshot to June 2026) includes a few renamed and split-off companies.
Outside studies agree on R: the index effect fell from 7.4% in the 1990s to under 1% (Greenwood and Sammon).
Nothing passed, so none of the three went through the Monte Carlo. Tries: about 211.
