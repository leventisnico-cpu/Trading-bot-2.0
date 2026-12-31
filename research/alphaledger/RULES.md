# Rules taken from AlphaLedger's top traders (written before any test was run)

Source: the ten strategies on app.alphaledger.ai/public/signals, read 2026-12-30 (`leaders.csv`).
Their trade lists show two ways of making money:

- **Layering** (Tasman, Iron Pulse, Hydra, Eclipse, Prime Momentum): when a trade goes against
  them they add more, often larger, then close the whole group at once.
- **Breakout with a stop** (Yen Vector): many small losses, fewer but larger wins.

## A. Snap-back with a stop (their markets, without the layering)
AUDCAD, NZDCAD, AUDNZD, NZDCHF, daily prices from 2004.
- z = (close - 20-day average) / 20-day standard deviation.
- z >= 2: sell at that close. z <= -2: buy at that close. One position per market, never added to.
- Stop at 2 x 14-day average range. Exit when the close is back at the 20-day average, or after 10 days.
- 0.5% of the account at risk per trade. Round-trip cost 2.5 pips, plus 0.5 pip on a stop.
- Halves: 2004-2014 and 2015-2026.

## B. Breakout with a stop (Yen Vector)
USDJPY, hourly prices from March 2024. EURUSD and GBPUSD run as a side check only.
- Hourly close above the highest high of the previous 24 hours: buy. Below the lowest low: sell.
- Stop at 0.25 x the 14-day average daily range, target 3 x the stop, out after 36 hours.
  If stop and target fall in the same hour, the stop counts. One position at a time.
- 0.5% at risk per trade. Round-trip cost 1.2 pips, plus 0.5 pip on a stop.
- Halves: split at 2025-08-01.

## C. Copy of the layering (to measure its danger, never a candidate)
AUDCAD and NZDCAD, one account. Sizes and spacing from Tasman's trade list.
- Start against the 20-day average. Add every 0.4 x the daily range that price moves against it:
  1, 1, 2, 2, 3, 4 units; one unit is 0.4 x the account.
- Close everything at 0.35 x the daily range average profit. No stop, as the lists show none.
- Run on daily prices from 2004. Also run with the -10% halt that Tasman promises.

## Pass mark for A and B
Positive after costs in both halves, t of at least 3.0 over all trades (this project has already
tried about 190 rules, so t = 2 happens by luck), and largest fall under 8%, a funded account's limit.
Nothing is tuned after the first run. Interest paid or earned overnight is not included.
