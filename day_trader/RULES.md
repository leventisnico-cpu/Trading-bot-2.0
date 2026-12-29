# Day trading rules under test

Written 2026-12-29, before any result was seen. Changing a rule makes a new test.

**Data.** Yahoo 5-minute bars, about 60 sessions to 2026-12-28, for the S&P 500 list in
`universe.csv`. The first 14 sessions only warm up the averages. Early closes are skipped.

**Costs, every trade.** 2.5 basis points of price a side for spread and slippage, plus
$0.0035 a share a side. A stop fills at the stop or at the bar's open if that is worse.
If one bar touches stop and target, the stop counts.

| Test | Rules |
|---|---|
| S1, the skill as shipped | 15-minute opening range. Buy at the close of the first 5-minute bar that closes above it, 09:50 to 15:30. Stop at the range midpoint, target 1R, out at 15:55. Every stock that triggers. |
| S2, the skill on busy stocks | S1, but only the 20 stocks whose first 15 minutes traded the most volume relative to their own previous 14 sessions (ratio above 1, price above $5, daily range above $0.50). |
| S3, the published version | Zarattini, Barbon and Aziz, "stocks in play": the first 5-minute candle sets the direction; the 20 stocks with the highest relative volume in it; stop order at the candle's high (long) or low (short); stop 10% of the 14-day average daily range away; out at 15:55. If the entry bar also reaches the stop, it counts as stopped. |

**Pass mark.** Average result after costs above zero with t of at least 2.4 (three tests),
measured on daily averages because trades on one day move together, and above zero in both
halves of the period. 45 sessions is a short, single market mood, so even a pass only earns
a place on practice money.
