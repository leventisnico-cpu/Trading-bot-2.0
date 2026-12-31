# Big size: the same team, about $190,000 a position, on paper

Written 2026-12-30, before this combination was run on any price. In force from the open of 2026-12-31.
Nico, 2026-12-30: "we should be making 1,000$ per trade not 1,000$ a month. Fix it. Then we'll test it out on paper trade".
Read as: a size at which a typical winning trade is about $1,000. An average of $1,000 a trade, losers included, is out of reach with these strategies.

- **Size:** 1.9 times the account on every trade, whatever the day's normal move, so about $190,000 (lowered from 2.0 before the first trade, so a paper account with 2x buying power does not refuse it). One position at a time.
- **Out by 11:00 AM, from 2026-12-31, on Nico's order** ("the market moves between 9:30 am to 11:00 am the most, we should be out the latest by 11"): whatever is open at 11:00 is
  closed at that price, and nothing new is opened from 11:00 on. So the only entries are at 10:00 and 10:30. This replaces 15:55 below. Written before it was run on any price, and before the first trade.
- **From Monday 2027-01-04 the movement forecast sets the size, on Nico's choice of 2026-12-31 ("Size by expected movement").** Smaller on wild days, up to 2.0 times the account on calm ones,
  1.9 on a usual day. The quant desk (`quant_desk/`, PR 22) writes the size once, before the 10:00 look, to `quant-desk/sizes.csv`; it never changes afterwards. A day without a row in time uses 1.9. If TradingView does not
  accept the full size, that order is rounded down and the difference logged. Version 3 is not touched.
- **Yardstick, Nico, 2026-12-31:** "making 1000$ a day no matter if it's bullish or bearish". Each day's result is reported against $1,000. It is a target, not a promise, and never a reason to
  force a trade or go bigger. The size is the same every day, long and short.
- **Gap and go** first: if the open is at least half a normal day's move away from yesterday's close, and the price at 10:00 is further out than the open, go
  with it at the next price. Out on the first 5-minute close back through the open, or at 15:55 (12:55 on short days). Nothing else is traded that day. Quiet days included, as in its test.
- **All other days:** version 3 of DAY_RULES.md, unchanged (half-hourly breakaway, no quiet days).
- Emergency stop at 3 normal days, news holds and costs (1 cent a share a side) as in version 3. No new trade after a 3% loss in a day. No halving of the size.
- **Attempts instead of a loosened stop.** Each attempt starts with $100,000. At a 6% fall from its best it has failed, exactly like the go-live limit. That is recorded, and the next
  day a new attempt starts with $100,000. So paper trading goes on, and the number of failed attempts stays in view.

**It never counts for going live.** `boss/RULES.md` judges only version 3 in `daytrades.csv` at its own size, limits and count, which do not change.
This account is written to the `big/` folder. Gap and go and the size were chosen after seeing the results, and gap and go was practically zero on 2024 to 2026
(+0.6% a year at full size, t 0.11), so this is practice, not proof.

## Past trades at this size, run after the rules above were committed (4f7bc38)

2020-01 to 2026-12, put together from the test thread's trade lists for gap and go and version 3 (prices already used for choosing). After costs:

| At 1.9 times the account | Trades | Won | Average win | Average loss | Average trade |
|---|---|---|---|---|---|
| All | 1,333 | 39% | +$1,162 | -$603 | +$82 |
| 2020 to 2023 | 749 | 41% | +$1,353 | -$703 | +$148 |
| 2024 to 2026 | 584 | 36% | +$877 | -$488 | -$2 |
| Gap and go, 2024 to 2026 | 135 | 33% | +$1,469 | -$551 | +$107 (t 1.0) |
| Breakaway, 2024 to 2026 | 449 | 37% | +$718 | -$467 | -$34 |

13 attempts failed at the 6% fall. Worst day -$7,217. So a typical win is about $1,000, and since 2024 the losses have eaten all of it.
The code gives the same gap-and-go trades as the lists on October to December 2026, and on the other days the same trades as version 3's own code.

First run at 2.0 times the account, before the size was lowered so the order fits: average win $1,230, loss $640, trade $87, also 13 failed attempts; since 2024 $925, $517 and $0.

## Out by 11:00 against out by 15:55, compared by the test thread on 2026-12-31 after the rule was in force

$190,000 a position, after costs, prices already used. No other exit time was tried.

| | Trades | Won | Average win | Average loss | Average trade | t |
|---|---|---|---|---|---|---|
| 2020 to 2023, out by 15:55 | 759 | 41% | +$1,066 | -$549 | +$115 | 2.72 |
| 2020 to 2023, out by 11:00 | 399 | 50% | +$605 | -$512 | +$48 | 1.30 |
| 2024 to 2026, out by 15:55 | 587 | 36% | +$729 | -$405 | +$3 | 0.09 |
| 2024 to 2026, out by 11:00 | 282 | 48% | +$466 | -$410 | +$9 | 0.26 |

Seven years: 15:55 made $89,007 with a worst fall of $30,289; 11:00 made $21,742 and $11,503. Since 2024 the two are equal and neither shows an edge. (The first table above restarts at
$100,000 after each failed attempt and lets positions grow, so its dollars differ.) 9:30 to 11:00 is 23% of the day and about 37% of its movement; the average move from 11:00 to the close (0.50%) is larger than from the open to 11:00 (0.37%).

## Taking the profit at +$1,000, compared by the test thread on 2026-12-31 (not in force)

Out by 11:00, $190,000 a position, after costs, prices already used, only this level tried. Average trade without and with the target:

| | 2020 to 2023 | 2024 to 2026 |
|---|---|---|
| All | +$48, +$48 | +$9, -$3 |
| Longs | +$80, +$73 | -$35, -$28 |
| Shorts | +$9, +$18 | +$68, +$31 |
| Days at +$1,000 or more | 3.4%, 6.5% | 1.7%, 3.3% |
| Days with no trade | 60.3% | 62.4% |

Seven years: $21,742 without it ($12 a trading day), $18,435 with it ($10). The difference is within luck. No reason to add it.
