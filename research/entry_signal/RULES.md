# A stronger entry signal: rules, written before any run (2026-12-31)

Nico asked for the best entry signal. More than 190 rules were tried before, nearly all on SPY's own chart.
So nothing here is a chart pattern on SPY. Each idea needs information the team does not use yet, a published reason,
and fits the limits: day trades, long and short, free data, practice money.

## Rejected from the literature, not run
- Opening range breakout on "stocks in play": two outside tests with real spreads lose money
  (github.com/js3872/Pricing-the-Fill, -0.086 R a trade 2020-2026; Elangovan 2026, -0.24% a trade 2024-2026).
- End-of-day reversal (Baltussen, Da, Soebhag): 3.6 bp a day before costs, less than one spread.
- Intraday residual reversal every 30 minutes (Brogaard, Han, Kim): 4.4 bp before costs against about 15 bp of costs.
- Economic surprises at 10:00 (one-minute trade): the published test ends in 2010 and needs paid forecasts and speed.

## Stock signals: a sharper version of the big gap fade (X in ../stock_day/RULES.md)
- V: X, only when yesterday's VIX closed at 20 or higher (Nagel 2012: reversals pay when VIX is high; 20 is the level
  used by the outside test of Brogaard and others).
- I: X, with the gap measured against SPY and the stock's own industry fund (Hameed and Mian: reversal inside an industry
  is about 3.5 times as strong in large stocks). Fund = the one of 25 with the highest correlation of overnight moves,
  after SPY, over the previous 126 days; loadings from the same days; both one day old. Gap left over divided by its
  usual size over 63 days, 2 or more: fade.
- **VI (main): I, only when yesterday's VIX closed at 20 or higher.**

In at the open, out at the close, difference offset with SPY, 5 bp a trade (10 bp also shown).
Size: at most 5% of the account in one stock, 100% together, as in the practice account.

Prices: 1) S&P 500 2005-2021, already used, only to see if V, I or VI beats X. 2) 2015-2026 on S&P 400 and 600 stocks that are
not in our S&P 500 list. These were never opened. 3) S&P 500 2022-2026: opened once for X, never for V, I or VI.
A rule passes only with t of 2.5 or more in 2) and 2 or more in 3) after costs, with the shorts alone above zero
before costs in both (missing failed companies flatter only the buys). X on 2) is shown as a repeat of the old result.
2) uses 10 bp, because smaller stocks cost more.

## SPY signals from other markets, for the team
Known at the open, trade SPY from open to close, 1.2 bp a trade. Each: today's overnight move of the other market, minus what
SPY's own gap explains (regression over the previous 252 days), divided by its usual size. At 1 or more trade.
- A: volatility fund VIXY higher than SPY's gap explains: short SPY; lower: buy.
- B: high-yield bond fund HYG higher than explained: buy; lower: short.
- C: average S&P 500 stock's gap higher than explained: buy; lower: short.
- D: days with the monthly jobs or inflation report at 8:30 and a gap of at least half a normal day: go with the gap.
Pass: t of 2.5 or more up to 2021 (four tries), then 2022-2026, opened only for survivors, t of 1.65 or more.
A survivor is then looked at with the 11:00 exit.

Tries before this: about 200. This adds 7 (8 with the research team's idea below). Also reported: how related the results are to each other and to the current entries.
Nothing is changed after a run.

## Added after the run above, before looking: is the entry real?
The gap is measured with the opening price itself, so a false opening price would look like a reversal. Repeated with later entries:
at 9:35 (5-minute prices, last 60 days) and at 10:30 (hourly prices, last 730 days), against the same trades from the open.
Also from the research team, one screen on hourly prices: at 10:30, RSP's return since 9:30 minus SPY's; top fifth of its last
60 days buy SPY, bottom fifth short, out 11:30. Needs t of 2 after 1.2 bp. (Their version is 10:00 to 11:00; free prices of that kind
reach back only 60 days.) Their second idea, bonds confirming the 10:00 news, gives about 20 trades a year and can never be proven: not run.
