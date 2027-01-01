# The wide search: 35 day-trading strategies, 13 of them short only (written before the run, 2026-12-30)

Nico, 2026-12-30: "Tonight we'll go through every strategy till we're confident on our system. I also want strong short strategies to take advantage on crashes
or when the market is down." SPY only, nothing held overnight.

## How luck is kept out

With enough tries something always looks good, so each round uses prices the choice was not made on.
Nico, later the same evening and still before any run: "we will test from 2020 to 2026. With the different strategies. And we will replay trades". So 2020 on comes first:
1. **Round 1**, SPY 5-minute, **2020 to 2023** (crash of 2020, falling market of 2022). All 35. Goes on if, after costs: t of at least 1.65, above zero with 0.4 bp more
   cost a side, above zero without its best year, and at least 20 trades. With no real edge anywhere, one or two of 35 get through by luck.
2. **Round 2**, 2005-10 to 2019 (2008, 2011, 2018). Only the survivors, k of them: t of at least the one-sided 5% level shared over k (k=1: 1.65, 2: 1.96, 3: 2.13, 4: 2.24,
   5: 2.33, 6: 2.39), and above zero with 0.4 bp more cost.
3. **Final check**, 2024-01-01 to 2026-09-30. The list of what is left, with S1Q of DAYTYPE_RULES.md (the team's version 3), is committed first; then the prices are opened
   once. Above zero after costs with t of at least 1.65 is "confirmed"; above zero with less is "not contradicted"; below zero is "contradicted".
   All 35 are shown for 2020 to 2023 and 2024 to 2026 so Nico can compare, but a strategy off the list cannot be added because it did well in 2024 to 2026.

Costs: the larger of 1 cent a share and 0.6 bp a side. Sizing as S1 (2% daily risk, at most 4 times). Decide at a bar's close, fill at the next open, out at 15:55.
No number is tuned or changed after a run. "Unit" = standard deviation of the last 14 daily moves. "Bear" = yesterday's close below its 200-day average.
Tries so far 153, now 188. W16 to W18 and K1, K2 build on S1, whose totals in both periods are known.

## Long and short

| | Source | Rule |
|---|---|---|
| W1 | Gap and go | Gap of at least half a unit and 10:00 further out than the open: go with it, out on a close back through the open |
| W2 | Gap reversal | Same gap, but 10:00 is back inside the open: go against the gap, out on a close beyond the first half hour's extreme |
| W3 | Zarattini, Aziz 2023, 5-minute opening range | Direction of the first bar, stop at its other end (on a close) |
| W4 / W5 | Opening range, 30 / 60 minutes | First close outside it until 15:30, out on a close beyond the other side |
| W6 | Gao, Han, Li, Zhou 2018 | At 15:30, the direction of the move from yesterday's close to 10:00 |
| W7 / W8 | Leveraged fund and hedging flows | Move since yesterday's close of at least one unit at 15:30 / 14:00: same direction |
| W9 | Noon trend day | At 12:00 at least half a unit from the open: same direction, out on a close back through the open |
| W10 | EMA 9 and 20 cross, 5-minute | Always with the cross, 10:00 to the close |
| W11 | Donchian 20 bars | Close beyond the last 20 bars of the day: that way until the opposite |
| W12 | Bollinger 20, 2 | Close outside the band: back to the middle |
| W13 | RSI 14 | Under 30 long, over 70 short, out at 50 |
| W14 | MACD 12, 26, 9 | With the cross, 10:00 to the close |
| W15 | First-hour trend | All closes from 9:35 to 10:30 on one side of VWAP: that way until a close across VWAP |
| W16 / W17 / W18 | The S1 paper's own remarks | S1 only after the narrowest range of 4 days / when the 5-day RSI is under 50 / Wednesday to Friday |

## Long only

| W19 | Bounce | Yesterday fell at least 1.5 units: long 9:35 to the close |
|---|---|---|
| W20 | Turnaround Tuesday | Monday closed lower: long on Tuesday |
| W21 | Turn of the month | Long on the last and first three sessions of a month |
| W22 | Lucca, Moench: before the Fed | Long on scheduled Fed days, 9:35 to 12:25 |

## Short only, for falling markets

| K1 / K2 | S1, short side only | In a bear market / on wild days (unit of at least 1.2%) |
|---|---|---|
| K3 | Gap down and go | Bear, gap down of at least half a unit, 10:00 below the open: short, out on a close above the open |
| K4 | Break of yesterday's low | Bear, first close below it until 15:30: short, out on a close above VWAP |
| K5 / K6 | Crash flows | Down at least one unit since yesterday's close at 14:00 / 15:30: short to the close |
| K7 | Failed rally | Bear, from 10:30: a close under VWAP after one above it: short until a close above it |
| K8 | Crash carries on | Yesterday fell at least 1.5 units: short 9:35 to the close |
| K9 | TradingView, SPY Bear Regime Short System, day part only | Yesterday 2% or more below the 250-day average, above the 5-day average, 3-day RSI over 70: short all day |
| K10 | Opening range breakdown | W4, short side only, bear |
| K11 | Weak open | Bear, 10:00 below the open and below VWAP: short, out on a close above the open |
| K12 | Death cross | 50-day average below the 200-day and yesterday below the 50-day: short all day |
| K13 | New lows in a wild market | Yesterday the lowest close of 20 days and unit of at least 1.2%: short all day |

Also reported for the short rules: result in the big falls (2007-10 to 2009-03, 2011-07 to 2011-10, 2018-10 to 2018-12, 2020-02-20 to 2020-03-23, 2022-01 to 2022-10) and
what they cost in the rest of the time. Concretum (the S1 authors) found no link between VIX and S1's short profits and that a 200-day filter gave profit away.

## Round 1 (2020 to 2023) and round 2 (2005-10 to 2019), 2026-12-30

Round 1 let three of 35 through; one or two were expected by luck alone.

| | Round 1: t | A year | Round 2: t (needs 2.13) | A year | Years up | Largest fall | |
|---|---|---|---|---|---|---|---|
| W1 gap and go | 2.37 | +12.0% | **3.17** | +7.1% | 12/15 | 10% | **passed** |
| W16 S1 after the narrowest day of 4 | 3.54 | +9.9% | **2.62** | +4.8% | 11/15 | 13% | **passed** |
| W18 S1 Wednesday to Friday | 3.70 | +22.0% | 0.55 | +1.7% | 9/15 | 39% | failed |

**None of the 13 short-only rules passed round 1.** Best t: K5 0.76 and K3 0.75. K7, K12 and K13 lost. W6, W10 to W14 (the common indicator rules) lost clearly.
Not fully independent: before this list was written, S1 was already known to do well on gap days in 2005 to 2023, and W1 is also a gap-day trend trade. W16 comes from the S1 paper, which used
2007 to 2024 itself.

## The final list (committed before opening 2024 to 2026)

- **S1Q**: S1 without quiet days (the team's version 3, exactly as it stands)
- **W1**, **W16**: as above
- **P**: one third of the size in each of the three, every day. This is the main one, because it is the system the team would trade.

Final check as written above, on 2024-01-01 to 2026-09-30. The last quarter of 2026 was used by the team already and is only shown.

## Final check, 2024-01-01 to 2026-09-30, opened once on 2026-12-30

**Nothing is confirmed. The main one, P, lost.** After costs, full position size:

| | Trades | t | A year | Years up | Largest fall | Verdict |
|---|---|---|---|---|---|---|
| **P** (main) | 846 | -0.39 | -1.6% | 1/3 | 18% | **contradicted** |
| S1Q (team version 3) | 553 | -0.63 | -4.7% | 1/3 | 37% | **contradicted** |
| W1 | 125 | 0.11 | +0.6% | 1/3 | 14% | not contradicted, but practically zero |
| W16 | 168 | -0.23 | -0.8% | 2/3 | 9% | **contradicted** |
| S1 (team version 2, for comparison) | 625 | 0.04 | +0.4% | 1/3 | 28% | |

By year, P: 2024 +9.7%, 2025 -6.3%, 2026 to September -8.0%.

**Leaving out quiet days went the wrong way.** On the 77 quiet days since 2024 S1 made +17.8 bp a day, on the others -2.1 bp (t of the difference 1.33, so noise is enough to
explain it). Over 2005 to 2026 quiet days are still worse (t -2.89), but that number contains the years in which the rule was found.

**Short only.** K5 (down at least one unit at 14:00: short to the close) made +5.4% a year (t 1.61, 78 trades, 3/3 years), and W8, the two-sided version, +5.5% (t 1.33).
Both had failed round 1, so they are not on the final list and cannot be added because of this: they are the best of 36 looked at afterwards. K5 over 2005 to 2026: t 1.07.
Only new days can test them. K8 (short the day after a big fall) lost again: -7.8% a year.

Data: 5-minute SPY from Astral, 750 days, equal to the older file on all 10,062 shared bars. Two trading days are missing at the source, 2026-04-14 and 2026-04-28. They
cannot turn P or S1Q into a confirmed result, but W1 is so close to zero that its sign could change. News days: bls.gov and federalreserve.gov.

SPY 5-minute prices from 2005 to 2026 are now used up for choosing rules. Anything new has to be judged on days that have not happened yet.

## Trade lists

`trade_lists.py` writes one csv per strategy for the TradingView replays: 2020-01-01 to 2026-12-30, $100,000 account, at most half of it in SPY and 0.25% at stake on a normal day's
move, after costs. P is S1Q, W1 and W16 at one third size each and has no list of its own. These rules have no fixed stop price; they leave on their signal or at the end of the day.
