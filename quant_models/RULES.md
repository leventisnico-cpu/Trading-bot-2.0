# The 13 models from Nico's reference document: what was tested, and how

Nico, 2027-01-01: "Analyze these quant strategies and make sure the team understands them and masters them so we can use it to better predict market movements and better place our strategies and trades."

Nine of the 13 were already in use, already failed, or need something the team does not trade (see the table in MODELS.md). Four had never been tried here.
This page was written and committed before any of them was run. One setting each, taken from the document where it gives one. Nothing is changed afterwards.

Trades: the 681 past big-size trades (2020 to 2026, out by 11:00, `BIG11.csv`), after costs, as a return on the position. These prices are used up,
so a pass here only earns a record on new days. A fail is final. All inputs are known before the trade opens.

1. **GARCH(1,1), Student-t** (model 9). SPY close to close, fitted on the last 1,000 days, again every 21 days, one-day forecast. Rival: the movement forecast in use (HAR with VIX).
   2010 to 2026, QLIKE. **Pass:** lower loss than HAR with VIX with t above 2 on months, both on the day's variance and on plain squared daily moves.
2. **Hidden Markov regimes** (model 7). Two states, Gaussian, daily SPY returns, all days since 2004, refitted every 63 days, states sorted by spread, filtered probability only (never smoothed),
   read at the close before the trade. Wild means above 50%. **Pass as a gate:** trades in the two states differ by t above 2.64 (the day-type bar), and in the same direction in 2020 to 2023 and 2024 to 2026.
3. **Trade filter, meta-labeling** (model 12). Label: did the trade make money after costs. Inputs: rule (gap and go or breakaway), side, entry time, gap, move since the open and the last 1, 5 and 20 days
   (each in the trade's direction and divided by the day's forecast), forecast, VIX, its one-day change, probability of the wild state, weekday. Boosted trees (100, depth 2, rate 0.05, half the rows each, at least 20 in a leaf)
   and, as the document asks, a straight-line (logistic) rival. First fit after 200 trades, again every 50, one day left out between learning and use. A trade is kept when its
   chance is above the break-even win rate of the trades learned from. **Pass:** kept trades beat skipped ones by t above 2, kept trades average above zero with t above 2, the difference is above zero since 2024 too, and the trees beat the straight line. Then Monte Carlo.
4. **Jump risk** (model 6). Merton's mixture (up to 10 jumps, maximum likelihood) and a plain normal curve, both fitted on the 2020 to 2023 trades divided by their day's forecast, then the 1-in-20 and 1-in-100 loss counted on 2024 to 2026.
   **Pass:** its 1-in-100 loss is broken a believable number of times (binomial p above 0.05) and its 1-in-100 error is smaller than the normal curve's. It measures risk; it picks no trade.

Also shown, without a pass mark: the chance of a 6% fall in a year when past days are drawn in runs of 10 (model 3, block bootstrap) instead of one by one.

Tries added to the project's count: 5 (GARCH, regimes, two filters, jumps).

## After the run

Run once, 2027-01-02. All four failed; results in MODELS.md. Afterwards, outside the tests, two checks that the code is sound: wild days really moved more, and Merton's fit recovers jumps put into made-up data.
The check of whether the regime adds to our movement forecast (t -0.7) was also made afterwards.
