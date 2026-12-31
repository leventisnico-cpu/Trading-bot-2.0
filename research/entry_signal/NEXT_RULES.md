# Next round: a learned entry, and volume beside the move

Written on 2026-12-31 before any run. Nothing here is changed after a result.

## Why these two

About 239 hand-written entries have been tried, one pattern at a time. Two things were not tried.

1. **Let a model look for the pattern.** If price, volume and the other markets hold any usable hint about
   SPY before 11:00, a model trained only on earlier years should find some of it. This one test stands in for
   thousands of hand-written entries, and it is judged only on years the model never saw.
2. **Volume tells news from noise.** Llorente, Michaely, Saar and Wang (2002): moves made on information tend to
   go on, moves made by people who just need to trade tend to come back. Volume in the first hour is known at
   10:30, so unlike the gap fade this can be entered at a real price.

## Part 1, SPY, out at 11:00

- Entry at 9:35, 10:00 or 10:30, at the opening price of that minute. Only finished minutes before it are used.
- Inputs: the gap, the move since the open and over the last 5, 15 and 30 minutes, place in the day's range,
  distance from VWAP, distance from yesterday's high, low and close, volume and movement against the usual at that
  time, yesterday's move, last half hour, the last 5 and 20 days, VIX and its last change, weekday, jobs or
  inflation day, and the overnight move of 12 funds (bonds, credit, gold, oil, dollar, volatility, other indexes,
  sectors). All moves are divided by SPY's usual day move.
- Two models with fixed settings: a straight-line one (ridge) and a tree one (gradient boosting). Each January
  they are trained again on all earlier years, from 2005 on.
- Trade only when the forecast is stronger than two thirds of the last 250 forecasts. Forecast up is long, down
  is short. 1.2 bp a trade.
- 6 tries (3 times, 2 models). **Mark: t of 2.5 or more on 2011 to 2019.** Only what passes is run on 2020 to
  2026-04, where it needs t of 2 or more. Knowledge of those years helped nobody pick the inputs' signs, because
  the model sets them, but the inputs themselves were chosen by someone who has seen other tests on these years.

## Part 2, S&P 500 stocks, 10:30 to 15:30

- Move: from yesterday's close to 10:30, minus SPY's, divided by its usual size (63 days).
- Volume: first-hour volume against the stock's own last 20 days, divided by the middle stock's figure that day.
- Entry at the opening price of the 10:30 bar, out at 15:30, SPY against the difference, at most 5% a stock and
  1 times the account in all. 5 bp and 10 bp a trade.
- **N1:** move of 2 or more and volume of 2 or more: go with it.
- **N2:** move of 2 or more and volume of 1.25 or less: against it.
- Mark for N1 and N2: t of 2 or more at 5 bp on 2024-02 to 2025-06, then again on 2025-07 to 2026-12.
- **N3:** the tree model ranks all stocks at 10:30 on gap, first hour, volume, place in the range, yesterday,
  the last 5 and 20 days, usual size and the stock's own last 20 days between 10:30 and 15:30. First 250 days are
  only for learning, trained again every 63 days. Buy the best 10, short the worst 10. Mark: t of 2.5 at 5 bp.
- Weakness: hourly prices go back only to 2024-02 and cover today's members, so stocks that were removed
  are missing.

9 tries, project total about 248. Anything that passes goes through the Monte Carlo before it goes to the team.
