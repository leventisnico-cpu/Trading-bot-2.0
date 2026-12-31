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

## Results of parts 1 and 2 (run once, after commit db454ea)

One crash was fixed between the two runs (two stocks without daily prices); no rule changed.

| SPY, 2011 to 2019 | trades | before costs | after 1.2 bp | t |
|---|---|---|---|---|
| 9:35, line | 695 | +1.03 bp | -0.17 | -0.12 |
| 9:35, trees | 734 | +1.76 | +0.56 | +0.42 |
| 10:00, line | 692 | -1.64 | -2.84 | -2.57 |
| 10:00, trees | 739 | +1.43 | +0.23 | +0.21 |
| 10:30, line | 718 | -1.29 | -2.49 | -3.09 |
| 10:30, trees | 729 | -0.65 | -1.85 | -2.44 |

All six failed. 2020 to 2026 was not opened.

| Stocks | days | trades | before costs | t at 5 bp | t at 10 bp |
|---|---|---|---|---|---|
| N1, 2024-02 to 2025-06 | 288 | 3,299 | -1.8 bp | -2.21 | -3.31 |
| N2, 2024-02 to 2025-06 | 288 | 2,369 | +4.7 (t 1.86) | +0.56 | -0.10 |
| N3, all days after learning | 480 | 9,440 | +0.6 | -1.91 | -4.10 |

All three failed. N2 has the sign the theory asks for, but costs take it. Its later half was not opened.

## Part 3, the gap fade decided before the open (written before any run)

The gap fades X and I passed or nearly passed only at the opening price, which was also the price that told us
to trade. That cannot be done. What can be done is to decide from the last price before the open and send an
order for the opening auction, which fills at the opening price. Yahoo's hourly prices since 2024-02 include
trading before the open, so this can be checked.

- X and I as in RULES.md, but today's gap uses the last trade before the open, for the stock, SPY and the funds.
  Yesterday's close, the usual size and the loadings use the same figures as before (earlier days only).
- Two decision times: **9:29** (last price of the 9:00 to 9:30 bar; the bar must exist) and **9:00** (last price
  of the 8:00 to 9:00 bar). The auction takes orders until 9:28, so the truth lies between them.
- In at the official opening price, out at the official close, SPY against the difference, 5% a stock at most, 1
  times the account. 5 bp and 10 bp a trade. All days from 2024-02-06 to 2026-12-30.
- For comparison only: the same days decided from the opening price itself.
- 4 tries, project total about 252. **Mark: t of 2 or more at 5 bp.** Whatever the result, no size, time or
  cut-off is changed afterwards.
