# Nico's VWAP pullback: rules, written before any run (2026-12-31)

Nico: "VWAP with 2 sets of deviation bands, 1 and 2 standard deviations. If price rises and holds above the first band,
you buy the first pullback. If it closes below the first bottom band and holds, you sell the first pullback. 5 minute timeframe."
Not defined by Nico, so fixed here, one reading each:

| | Reading |
|---|---|
| Lines | VWAP from 9:30, and bands at 1 and 2 volume-weighted standard deviations, as TradingView draws them |
| Holds | Two 5-minute closes in a row above the upper first band |
| First pullback | The first bar after that whose low touches the first band. If it closes above VWAP, buy at the next bar's open. If it closes at or below VWAP, no trade |
| Stop | VWAP as it stood at entry |
| Target | The second band as it stood at entry |
| Again | Only after two new closes in a row beyond the band |
| Short | The mirror image |
| Out | 11:00 at the latest. Last entry at 10:50. No trade if the entry is already beyond the stop or target |

If a bar touches both stop and target, the stop counts. A stop jumped over by a bar's open fills at that open.
- **N1 (main):** SPY, out by 11:00.
- N2: the same all day, last entry 15:30, out 15:55. Only to compare.
Cost 1.2 bp a trade on SPY.

Prices: Dukascopy 1-minute SPY from the first year it has, made into 5-minute bars. Its volume is its own, not the whole
market's, so it is first compared with Yahoo on the days both have. SPY prices of these years were used to choose other rules, never this one: a pass
is a reason to practise, not proof. Also shown: Yahoo's last 60 days on SPY and QQQ (Nico's image shows the Nasdaq), and on the S&P 500
stocks at 5 bp, where the t value counts days.
Pass for N1: t of 2 or more, above zero in both halves of the years, longs and shorts both above zero. Then the Monte Carlo. Tries: 2 more, about 213.
