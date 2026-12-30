# Big size: the same team, about $200,000 a position, on paper

Written 2026-12-30, before this combination was run on any price. In force from the open of 2026-12-31.
Nico, 2026-12-30: "we should be making 1,000$ per trade not 1,000$ a month. Fix it. Then we'll test it out on paper trade".
Read as: a size at which a typical winning trade is about $1,000. An average of $1,000 a trade, losers included, is out of reach with these strategies.

- **Size:** twice the account on every trade, whatever the day's normal move, so about $200,000. One position at a time.
- **Gap and go** first: if the open is at least half a normal day's move away from yesterday's close, and the price at 10:00 is further out than the open, go
  with it at the next price. Out on the first 5-minute close back through the open, or at 15:55 (12:55 on short days). Nothing else is traded that day. Quiet days included, as in its test.
- **All other days:** version 3 of DAY_RULES.md, unchanged (half-hourly breakaway, no quiet days).
- Emergency stop at 3 normal days, news holds and costs (1 cent a share a side) as in version 3. No new trade after a 3% loss in a day. No halving of the size.
- **Attempts instead of a loosened stop.** Each attempt starts with $100,000. At a 6% fall from its best it has failed, exactly like the go-live limit. That is recorded, and the next
  day a new attempt starts with $100,000. So paper trading goes on, and the number of failed attempts stays in view.

**It never counts for going live.** `boss/RULES.md` judges only version 3 in `daytrades.csv` at its own size, limits and count, which do not change.
This account is written to the `big/` folder. Gap and go and the size were chosen after seeing the results, and gap and go was practically zero on 2024 to 2026
(+0.6% a year at full size, t 0.11), so this is practice, not proof.
