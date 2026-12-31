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
