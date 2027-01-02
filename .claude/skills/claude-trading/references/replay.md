# Time machine (agent 3)

```
$D replay --bars spy.csv --plan P20261228-ab12cd
$D replay --bars spy.csv --symbol SPY --setup breakout --lookback 20 --stop-pct 2 --target-pct 4 --max-bars 10
```

Replay with explicit numbers first, then `plan` picks up the result as its evidence.
`--plan` works too, but needs `plan` run again afterwards. Its time limit counts weekdays,
including holidays.

**Prices.** A CSV with timestamp, open, high, low, close, oldest first. `fetch` saves Yahoo's
full daily history for the watchlist, and `replay` uses it when `--bars` is left out. Use as much
history as the source gives; 60 days cannot settle anything. If an Astral
connector is available, `astral_price_get` with `delivery="download"` works: save
the file and check its sha256. Close-only files run but can never pass.

**Setups.** `breakout` (lookback), `pullback` (lookback average, down_bars) and
`every_bar` (the control). An idea that fits none of these is not testable here
yet. Say so; do not approximate it with the nearest one and report that as a
test of the user's idea. Adding a setup means adding a function that uses only bars
up to the signal, plus a test that later bars cannot change it.

**How it fills.** Signal on the close, entry at the next open, spread, slippage and
commission both ways, gaps filled at the open, and stop first if a bar touches both.

A plan that enters on an intraday touch is therefore only approximately tested; say so.
`signal_on_latest_bar` and `last_signal` show whether the setup has already triggered.

**PASSED needs all of:** 100+ trades; expectancy above zero after correcting for
every variant ever tried on this desk; better than entering on every bar with
the same exits; and positive in the latest 30% of the time.

- `expectancy_r` is average profit per trade in units of risk. `lower_bound_r`
  is the cautious version and is the one to quote.
- `baseline_r` is what the market gave to anyone. A long setup on SPY that earns
  less than this has negative skill, whatever its profit.
- `trials` rises with each new variant and raises the bar for all. So write down the
  hypothesis first, run it once, and accept the answer. Do not sweep parameters
  or delete `replays.jsonl`.
- The latest 30% is only a fresh test the first time it is seen.

Prices usually leave out dividends, and taxes and currency conversion are not modelled.

A PASSED setup goes to paper trading for at least 60 days, then compare `stats`
with the replay. NOT PROVEN is a good outcome that cost nothing.

In the Trading-bot-2.0 repo, read `docs/PHASE_4_REPORT.md` and
`reports/strategy_credibility.md` first: strategies already tested there lost to
buy-and-hold, and that is the benchmark any new idea has to beat.
