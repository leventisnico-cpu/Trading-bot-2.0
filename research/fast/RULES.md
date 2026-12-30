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
