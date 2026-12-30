# Fast day trades on SPY and Bitcoin: rules fixed before any result

Written 2026-12-30, committed before the test was run. Changing a rule makes a new test. Practice money only.
Nico asked for proactive day trades on 1-minute and 5-minute charts, long and short, with nothing held overnight.

**All rules.** Decide on finished bars only, fill at the next bar's open. Position is long, short or flat, one per
market per rule, always the same dollar size (no borrowing). SPY day: 09:30 to 16:00 New York, last fill at the open of
the final bar. Bitcoin day: 00:00 to 24:00 UTC, every day, same rule for the last bar. Always flat at the day's end.

**R1, 5-minute breakaway** (Zarattini, Aziz and Barbon, "Beat the Market", published version without leverage).
- Usual move for a time of day = average of |close / day's open - 1| at that time over the previous 14 days.
- Upper line = max(day's open, previous close) x (1 + usual move). Lower line = min(day's open, previous close) x (1 - usual move).
- Look only on the hour and half hour, from 30 minutes after the open. Close above the upper line: go long. Below the lower: go short.
- Leave a long when the close is below the higher of the upper line and the day's average traded price (VWAP).
  Leave a short when it is above the lower of the lower line and VWAP. Leaving and turning around can happen at the same look.

**R2, 1-minute VWAP trend** (Zarattini and Aziz, "Volume Weighted Average Price", published version).
- After the first 1-minute bar: long while the 1-minute close is above the day's VWAP, short while below. Turn around at each cross.

**R3, 1-minute snap-back** (own rule; idea: a sudden stretch partly reverses once the rush is filled).
- Stretch = move of the last 15 minutes / the usual size (average absolute 15-minute move at that time of day, previous 14 days).
- From 30 minutes after the open until 60 minutes before the end: stretch of +4 or more, go short; -4 or less, go long.
- Target: half of the 15-minute move given back. Stop: a further half of that move against us. Otherwise out after 60 minutes.
  Judged on 1-minute closes, filled at the next open. No new entry for 15 minutes after an exit.

**Prices.** R1 on SPY: real SPY 5-minute bars (Astral). R2 and R3 on SPY: S&P 500 1-minute bars from Nico's PC (HistData),
because long 1-minute SPY history is not at hand; tick counts or, if missing, equal weights stand in for volume.
Bitcoin: Binance BTCUSDT 1-minute bars. Shorting Bitcoin needs a perpetual or CFD; its funding cost is not counted.

**Periods.** First test: SPY R1 2016-2023, S&P 500 R2 and R3 2020-2023, Bitcoin 2018-2023. Held back and opened once, only for
a rule and market that passes: 2024-01-01 to 2026-12-29. The 2020-2023 index prices were used for 13 earlier ideas, one of them
(families 8 and 10) a relative of R1 that broke even before costs, so a pass there is only a screen.

**Costs, each side of a trade.** SPY 0.01% of the amount; Bitcoin 0.05%. Also reported: before costs, and the cost at which the
result reaches zero.

**Pass mark, first test.** Average day after costs above zero with t of at least 2.4 (six tests: three rules, two markets), and
above zero in both halves of the period. **Final check.** After costs above zero with t of at least 1.65 and yearly Sharpe above 0.5.
This adds six to the project's count of tries (about 83 before, 89 now).

Practice trading can start before the verdict, on Nico's order. It does not wait for a pass and is not evidence of one.

## Results of the first test, 2026-12-30

Nothing passed, so the prices from 2024 on were not opened. One basis point (bp) is 0.01%.

| Rule | Market, period | Trades | Won | Before costs, a trade | After costs, a trade | t after costs | Zero at a cost, each side, of |
|---|---|---|---|---|---|---|---|
| R1 breakaway, 5m | SPY, 2015-12 to 2023 | 1,744 | 35% | +2.7 bp (t 2.5) | +0.7 bp | 0.65 | 1.35 bp |
| R2 VWAP trend, 1m | S&P 500, 2020-2023 | 17,091 | 14% | +0.3 bp (t 2.0) | -1.7 bp | -8.8 | 0.16 bp |
| R3 snap-back, 1m | S&P 500, 2020-2023 | 1,135 | 47% | -0.6 bp | -2.6 bp | -3.1 | never above zero |
| R1 breakaway, 5m | Bitcoin, 2018-2023 | 6,070 | 20% | +0.2 bp (t 0.1) | -9.8 bp | -4.8 | 0.11 bp |
| R2 VWAP trend, 1m | Bitcoin, 2018-2023 | 92,963 | 7% | +0.5 bp (t 2.6) | -9.5 bp | -36 | 0.24 bp |
| R3 snap-back, 1m | Bitcoin, 2018-2023 | 15,409 | 51% | -0.9 bp | -10.9 bp | -18 | never above zero |

- R1 on SPY is the only one with a real move behind it before costs. After costs it made 1.5% a year with a 20% fall, lost in
  its first half (2016-2019) and made money in its second. Its published result, from the same years, assumes costs of about 0.15 bp.
- The Bitcoin moves these rules catch are far smaller than any fee an ordinary account pays.
- Averages use a constant trade size. S&P 500 days with over 10% of their minutes missing were skipped (910 days remain).
- Clarified when coding, before the run: R1 enters only when the close is also on the right side of VWAP, as in the paper.
- These periods are now used for R1 to R3. No tuning on them.

## The team's own day-trading rules, version 1 (written before the run)

`team/DAY_RULES.md` and `team/day.py` at commit dc8a3b1 (branch claude/project-thread-lhik0b), code used unchanged. SPY alone, Bitcoin alone,
and both together, 2018-01-01 to 2023-12-29. SPY fills and stops use 5-minute bars (no long 1-minute SPY history at hand), Bitcoin 1-minute.
Costs as the team has them: 0.01% and 0.05% a side. The stop of the whole account at a 6% fall is switched off, otherwise the test would end
early; the first day it would have acted is reported. News holds are not replayed, and Fed days only where the team's list has them.
Same pass mark, on daily account changes in %, for SPY alone and Bitcoin alone (two more tries, 91 now). Held-back prices open only after a pass.

### Results of the team's rules, version 1, 2026-12-30

Both markets fail, from 2018-02-01 to 2023-12-29. The held-back prices stay closed.

| Alone | Trades | Won | Before costs, a trade | After costs, a trade | R after costs | t of daily result | Best year |
|---|---|---|---|---|---|---|---|
| SPY | 3,747 | 32% | -1.5 bp (t -2.6) | -3.5 bp | -0.10 | -5.2 | -1.9% (2018) |
| Bitcoin | 13,351 | 23% | -1.1 bp (t -1.2) | -11.1 bp | -0.17 | -11.9 | -29.6% (2020) |
| Both | 17,058 | 25% | -1.2 bp (t -1.6) | -9.4 bp | -0.15 | -12.7 | -31.7% (2018) |

- Every year lost in both markets. With its 6% stop on, the shared account would have closed on 2018-04-06, after about two months.
- What each voter's view was worth over the next hour, before costs, in bp (SPY / Bitcoin): scanner +0.2 / -1.9, movers +1.1 / -2.2,
  big money +0.7 / +0.5, time machine -0.9 / -0.4, analytics +1.9 / +0.6, research -0.2 / +1.1. A round trip costs 2 / 10.
  No voter covers its costs over an hour. Looked at after the run and not tested for luck, so a lead at most.
- This is the same picture as R1: on SPY the day's usual band (analytics) is where the little there is comes from.
