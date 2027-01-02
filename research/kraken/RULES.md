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

## Results, 2027-01-02

| Idea | 2018-2023: Sharpe, a year, worst fall | 2024-2026: Sharpe, a year, worst fall | Fees a year |
|---|---|---|---|
| T, trend | 0.88, +4.6%, 9.5% | 0.00, -0.1%, 10.5% | 2.1% |
| **D, Donchian channels** | **1.10, +4.5%, 6.8%** | **0.18, +0.6%, 7.0%** | 1.4% |
| M, buy the dip | -0.38, -1.7%, 14.3% | -0.86, -4.2%, 16.5% | 1.4% |
| G, grid bot, whole account | -0.73, -31.5%, 92% | -0.66, -19.6%, 59% | 27.7% and 14.9% |
| Always long, sized like T and D | 0.78, +6.1%, 15.2% | 0.07, +0.2%, 16.9% | 0.4% |
| Half BTC, half ETH, whole account | 0.67, +24.2%, 88% | 0.22, -3.1%, 68% | - |

**D replaces T.** It was better in both periods, as the decision rule asked. `kraken_bot/` trades D.

Filling every order at 0.45% instead of 0.85%, D makes Sharpe 1.25 and then 0.40 (+1.5% a year).

D at larger sizes, 0.85% cost:

| Yearly swing aimed for, per coin | 2018-2023 | 2024-2026 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| 4% | +4.5%, fall 6.8% | +0.6%, fall 7.0% | +5.9% | -1.3% | -2.5% |
| 10% | +10.9%, fall 16.6% | +1.6%, fall 17.2% | +17.3% | -4.7% | -6.2% |
| 20% | +21.8%, fall 31.7% | +1.7%, fall 29.9% | +32.2% | -8.9% | -12.6% |

Reasons for doubt:

- D lost money in 2025 and in 2026. A Sharpe of 0.18 over three years cannot be told from zero.
- The gap between D and T may be luck. These prices had been used before, and this makes about 41 trials.
- BTC and ETH were picked knowing that they survived.

One correction was made after a first look: G was first run on hourly closes, as written above, which miss
most of the back and forth it trades. It was rerun on minute closes, which helped it (Sharpe -1.10 and
-1.01 before). With no fee it roughly breaks even, as theory says; the fee is what ruins it.
