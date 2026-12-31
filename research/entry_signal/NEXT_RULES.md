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

## Results of part 3 (run once, after commit b252b07)

2024-02-06 to 2026-12-30. The rows at 9:30 cannot be traded, they show what the same rule looks like on paper.

| Rule | decided at | trades | before costs | t at 5 bp | t at 10 bp | same trades as 9:30 |
|---|---|---|---|---|---|---|
| X | 9:30 | 18,598 | +12.0 bp | +1.56 | +0.32 | |
| I | 9:30 | 16,107 | +8.1 | +2.43 | +0.65 | |
| X | 9:29 | 21,344 | +7.9 | -0.46 | -2.35 | 53% |
| I | 9:29 | 26,246 | +2.3 | -1.68 | -4.49 | 35% |
| X | 9:00 | 21,592 | +6.7 | -0.94 | -3.08 | 39% |
| I | 9:00 | 28,849 | +2.2 | -1.59 | -4.63 | 26% |

All four failed. **This closes the lead "I".** Its gain belongs to the opening price itself: a stock whose first
price is a little too high or low comes back, and nobody can know that price before it is printed. It cannot be
caught by deciding earlier (here) or by entering later (`entry_check.py`).

## Part 4, a learned ranking of stocks, decided the evening before (written before any run)

The one entry on many stocks that can be done exactly as tested: decide after yesterday's close, buy and short
in the opening auction, leave in the closing auction. No opening price is needed for the decision.
Lou, Polk and Skouras (2019) found that what stocks do during the day and overnight each tend to repeat.

- Stocks and daily prices as in RULES.md. Inputs, all up to yesterday, all minus the average stock and divided
  by the stock's usual day move: average day-session and overnight move over 1, 5, 20, 60 and 250 days, place of
  the close in yesterday's range, volume against its 20 days, same weekday's day-session move over the last 10
  weeks, usual move, and yesterday's VIX.
- Same two models and settings as part 1 (ridge, trees). Trained each January on all earlier years from 2006.
- Buy the best 25, short the worst 25, 2% each. 5 bp and 10 bp a trade.
- 2 tries, project total about 254. **Mark: t of 3 or more at 5 bp on 2012 to 2019**, then 2 or more on 2020 to
  2026. The bar is higher because the list holds today's members only, which flatters any rule that buys losers.

## Results of part 4 (run once, after commit c240edb)

| Model, 2012 to 2019 | trades | before costs | t before costs | t at 5 bp | t at 10 bp |
|---|---|---|---|---|---|
| line | 100,599 | +1.2 bp | +1.66 | -5.43 | -12.51 |
| trees | 100,600 | +3.7 bp | +5.47 | -1.83 | -9.13 |

Both failed. The tree model does rank stocks (t 5.5 before costs, on a flattering list of stocks), but it pays
for 50 trades every day whether or not they are worth it.

## Part 5, one follow-up of the tree ranking (written after part 4, before its run)

Chosen after seeing part 4, so it is a new try and 2012 to 2019 cannot judge it. It gets **one run, on 2020 to
2026**, which part 4 never opened.

- Same tree model, inputs and training. The forecast, minus the day's average forecast, times the stock's usual
  day move, is the expected gain. Trade a stock only when that is more than the 5 bp a trade costs; long when
  up, short when down. At most 5% a stock and 1 times the account.
- 1 try, project total about 255. **Mark: t of 2.5 or more at 5 bp on 2020 to 2026-12-30.** No other limit is tried.

## Result of part 5 (run once)

79,740 trades from 2020 to 2026 (the run also held the unfinished 2026-12-31, one day of about 1,760):
+9.7 bp a trade before costs (t 1.90 by day), **t -0.26 at 5 bp, -1.2% a year**, t -2.90 at 10 bp. 2020 +7%,
2021 -1%, 2022 -3%, 2023 -11%, 2024 -1%, 2025 -9%, 2026 +8%. **Failed.** The average per trade looks better than
the account because many trades fall on the same few wild days, when each one gets little money.

## Round verdict

16 tries, none passed, project total about 255. Nothing reached the Monte Carlo step. The lead "I" is closed. What little can be
forecast is worth less than it costs to trade. All daily stock prices to 2026 have now been used for this ranking too.
