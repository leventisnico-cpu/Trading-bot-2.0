# Trader Drysdale's own four VWAP setups: rules, written before any run (2026-12-31)

Nico: "do more research on the VWAP strategy, I'm sure you can find it". Found: his free "VWAP Wave Core Setup Guide" (Drysdale Trading
Group, 2025, linked from traderdrysdale.com). Its charts are S&P 500 futures on 5 minutes, so SPY is the right market for us.
Two things differ from what we tested in VWAP_RULES.md: he waits for the "first sign of strength" after the pullback instead of
buying the touch, and the stop goes "a few points" beyond the pullback candle, not between the band and VWAP. He says himself
that the method needs judgement. The guide gives no numbers, so these are ours:

- Value area: between the first bands. Lines from OHLC4, as Nico gave. Bars of 5 minutes.
- **Acceptance** ("time or distance"): three closes in a row on that side (outside: or one close beyond the second band).
- **Sign of strength**: a bar that closes in our direction (against its open) and on our side of the line it tested, in the bar of the touch or
  the two after it. Otherwise the setup is over. Entry at the next bar's open.
- **Stop**: 0.03% (about 2 S&P points) beyond the furthest price since the touch.
- One position at a time in each setup. No trade when the target is not beyond the entry.

| | Setup | Waits for | Trade | Target |
|---|---|---|---|---|
| D1 | Price discovery continuation | acceptance outside, then first touch of the first band | away from VWAP | second band: long half off, rest rides with the stop at entry; short all off (Nico) |
| D2 | Fade value area extremes | acceptance inside, then a touch of either first band | back to VWAP | VWAP |
| D3 | Return to value | acceptance outside, then two closes back inside, then first touch of that band from inside | towards VWAP | VWAP |
| D4 | VWAP bounce | acceptance outside, then a close back inside, then first touch of VWAP | back to the side it came from | the first band on that side |

Each with the lines started at 9:30, and at 4:00 with the trades before the open (nearer to a futures session, wider bands at 9:30).
Each out by 11:00 (entries 9:45 to 10:50, Nico's rule) and out by 15:55 (entries to 15:30). So 16 versions.

Prices, costs, fills on 1-minute bars: as in VWAP_RULES.md, 1.2 bp a trade.
Round 1, 2005-2015: t of 1.65 or more after costs. By luck alone about one of 16 gets through.
Round 2, 2016 to April 2026, survivors only: t of 1.65 for one, 1.96 for two, 2.13 for three, 2.24 for four, and above zero since 2022.
Then the Monte Carlo, then new days. Tries: 16 more, about 229.

## Round 1 on SPY: all 16 failed (see Results). Added before looking at the Nasdaq
The open point from VWAP_RULES.md is the Nasdaq, the market in the video. Free 1-minute Nasdaq 100 prices from 2016 to 2026 exist (HistData, collected in
github.com/Darthh/Nasdaq-QQQ-Options-Data), but without volume. SPY's volume of the same minute is used as the weight. Check on 57 recent
days with QQQ: the lines move by 0.1 standard deviation in the middle case (0.5 in the worst 5%), and the width stays the same.
Lines from 9:30. The video's rule (N1 and N2 of VWAP_RULES.md) and D1 to D4, each out by 11:00 and by 15:55: 10 versions. Same 1.2 bp cost.
Round 1: 2016-2020, t of 1.65. Round 2: 2021 to April 2026, survivors only, limits as above. Tries: 10 more, about 239.

# Results, 2026-12-31: all 26 versions failed round 1, later years not opened

After 1.2 bp a trade. SPY 2005-2015 needs t of 1.65:

| | Lines from 9:30, out 11:00 | from 9:30, out 15:55 | from 4:00, out 11:00 | from 4:00, out 15:55 |
|---|---|---|---|---|
| D1 continuation | -0.64 bp, t -2.2 (2,055 trades, won 56%) | -1.39, t -5.5 | -0.66, t -2.0 (1,865, 56%) | -1.33, t -4.8 |
| D2 fade the extremes | -1.28, t -3.3 (683, 57%) | -1.65, t -8.4 | -1.68, t -5.4 | -1.67, t -8.4 |
| D3 return to value | -1.43, t -2.9 (607, 57%) | -1.45, t -5.0 | -1.63, t -3.6 | -1.57, t -5.7 |
| D4 VWAP bounce | -2.18, t -4.7 (740, 57%) | -1.44, t -4.6 | -2.05, t -4.4 | -1.33, t -3.9 |

Best before costs: D1 out by 11:00, +0.6 bp, half of what a trade costs. The setups win 49% to 58% of the time, but the losses are larger than the wins.

Nasdaq 100, 2016-2020 (1,225 days, SPY's volume as weight):

| | Out 11:00 | Out 15:55 |
|---|---|---|
| Video rule | -0.86 bp, t -2.3 (1,846 trades, won 36%) | -0.48, t -1.2 (4,163) |
| D1 | -1.17, t -2.1 | -1.54, t -3.2 |
| D2 | -2.45, t -4.2 | -1.89, t -6.5 |
| D3 | -1.64, t -2.4 | -2.52, t -5.5 |
| D4 | -2.06, t -3.4 | -1.28, t -2.4 |

Nasdaq futures can cost less than 1.2 bp. Even at no cost at all the best one, the video rule all day, makes +0.7 bp, and D1 to D4 make nothing or lose.
Fixed after round 1 on SPY: a bar touching both bands at once is now no trade in D2 (about 1% of its trades; the table has the corrected numbers).

## What others found
- A public search over 52,596 VWAP and band rules on Nasdaq futures, 2018-2026, found no proven edge; its best rule (buy a close beyond the first band
  with rising averages) has a 1 in 10 chance of being luck by its author's own count, who calls it a paper candidate only
  (github.com/abenoziyo-prog/trading-backtests, pull request 66).
- The best-known published VWAP strategy (Zarattini and Aziz, long above VWAP and short below) was repeated by an outsider: right direction,
  about an eighth of the profit, costs not counted (kaiyasuda.substack.com). Ours on the S&P 500, 2020-2023: +0.3 bp a trade before costs, -1.7 after.
- Drysdale's guide and site give no win rate or track record, and he says the method needs judgement. A person choosing among
  setups may do better or worse than fixed rules; that cannot be tested without a record of his trades.

VWAP is closed for this project unless something new appears, such as a verified trade record. Tries: about 239.
