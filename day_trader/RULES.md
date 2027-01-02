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

## Results, 2026-12-29

503 stocks, 44 sessions, 2026-10-22 to 2026-12-28. R is the amount risked on a trade.

| Test | Trades | Before costs | Costs | After costs | t | Verdict |
|---|---|---|---|---|---|---|
| S1, as shipped | 12,465 | -0.03 R | 0.08 R | **-0.11 R** | -3.8 | FAILED |
| S2, busy stocks | 475 | -0.13 R | 0.06 R | **-0.19 R** | -3.9 | FAILED |
| S3, published | 697 | -0.34 R | 0.19 R | **-0.54 R** | -5.6 | FAILED |

- Each lost in both halves of the period, and before costs as well.
- S3 depends on what happened inside the entry bar, which 5-minute prices hide. Giving it the
  benefit of the doubt every time still leaves -0.28 R after costs (t -1.7).
- Today's S&P 500 list was used for the past 60 sessions, and 44 sessions is one market mood.
  This does not prove the setups never work. It does mean there is no case for real money.
- These rules are not to be tuned on this period.

## Practice accounts, planned from 2026-12-29

**Never started.** Both were fired on 2026-12-29, before their first session, by the rules in
`boss/RULES.md`: each version already loses reliably on past prices. The plan was:

Two accounts of $100,000 of practice money, `skill` (S1) and `busy` (S2). Each takes the first
trades to trigger, most money traded first, inside the limits in `README.md`. Judged once, after
250 trades each (about four months): average after costs above zero with t of at least 2. Until
then the result says nothing either way. Expect a loss: over the 44 sessions above the
accounts would have lost 4.5% and 4.6%.
