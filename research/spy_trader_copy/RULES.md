# Copy of a public S&P 500 day trader: the rules, written before the test

Source: "ares MES" on Collective2 (collective2.com/details-list/141917670), 386 public trades,
September 2022 to December 2026. The author does not publish the rules. These were worked out from
the 2026 trades (about 100) against SPY 5-minute prices, before any profit was calculated for them.

What the trades show clearly:

- The entry sits about a quarter of the day's range back from the day's high (long) or low (short).
- The stop sits another quarter back, at the middle of the day's range, so the risk is a quarter of the range.
- A new day's high (or low) comes first. After a loss there is another try at the next one, up to about three or four a day.
- Winners are held to 15:55. Nothing is held overnight.

What is only a guess: which days are traded. The trades lean strongly to the side of the opening gap,
and few start before the range is about a quarter of a normal day's range.

## The rule tested (one version, no variants)

1. Normal range = average high-low range of the previous 14 days.
2. Open at least 0.1 normal ranges above yesterday's close: longs only. Below by as much: shorts only. Otherwise no trade.
3. Once the day's range so far is at least 0.25 normal ranges, and a new day's high (low) has been made since the
   last trade: limit order a quarter of the range back from that high (low). Stop at the middle of the range.
4. Levels come from completed 5-minute candles only. Entries 9:35 to 15:00, at most three a day.
5. Stop fixed at entry. Exit at 15:55 (12:55 on short days). If a candle touches the entry and the stop, it is a loss.
6. Costs: 1 cent a share each side. Stops fill at the stop, or at the open if the candle opens beyond it.
7. Result in R (1 R = the money at risk), 1% of the account per trade, position at most 4 times the account.

"Works" means: average R above zero with t of 2 or more on October 2022 to December 2025, and above zero in 2026.
Old SPY prices have been used about 190 times in this project, so even a pass would only earn a paper test.
