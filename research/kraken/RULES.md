# Which way of trading crypto's swings survives Kraken's fees?

Written 2027-01-02 before any result here was seen. The trend rule's own past is known
(`research/new_markets/RULES.md`); the other three are new to this project, trials 39 to 41.

BTC and ETH, half of the risk each, never short, never borrowed. Kraken serves Canadians on spot this way.

| | Idea | Rules, fixed in advance |
|---|---|---|
| T | Trend | Exactly `new_markets` idea B: share of 21, 63 and 252 day changes that are positive |
| D | Donchian channels | The published ensemble (Zarattini, Pagani, Barbon): 5, 10, 20, 30, 60, 90, 150, 250, 360 day highs; buy a new high, leave below the channel's middle, and that exit never moves down |
| M | Buy the dip | Buy a close below the 20 day average less 2 standard deviations, sell at the average |
| G | Grid bot | 10 rungs 2% apart either side of the price, half in coin to begin; a rung sold is bought back one rung lower; restarted around the price when it leaves the range by one rung |

- T, D, M: decided at the daily close, traded at the next open, sized as in idea B (4% yearly swing per coin).
- Cost: Kraken Pro's first tier since 2026-07-09 is 0.40% for waiting orders and 0.80% for immediate ones.
  T, D, M pay 0.80% + 0.05% slippage. G pays 0.40%, and every touch counts as filled, which flatters it.
- G uses hourly closes, unlevered with its whole account, so compare its Sharpe and not its return.
- Periods: 2018 to 2023, and 2024 to 2026-12-28. Cash earns nothing.

**Decision:** T stays the system unless another idea has a higher Sharpe in both periods. No tuning.
