# Quant fund formulas next to the team's trades

Nico, 2026-12-31: "build and implement hedge fund quant formulas". These are the published formulas funds use to measure movement, size, risk and cost.
They are **advice only**. The entries, exits, size and records of the team do not change because of them. None of them makes a losing rule win.

`python3 -W ignore quant_desk/report.py /mnt/project-files/` reads the team's files and writes `team/quant.json` (and its own `quant-desk/views.csv`).

| Question | Formula (`formulas.py`) | Source |
|---|---|---|
| How much will it move today? | `har`: regression on the last day, week and month of movement, plus VIX | Corsi 2009; `day_variance` Garman and Klass 1980; compared with `ewma`, RiskMetrics 1996 |
| Is that forecast good? | `qlike` | Patton 2011 |
| How likely is +$1,000 by 11:00? | `reach`: normal distribution, reflection principle; and past trades at today's movement | textbook; Hull and White 1998 |
| Is there an edge, and how sure? | `expected`; `crowd` and `shrink`: pulled towards all strategies tried | Efron and Morris 1975, Paule and Mandel 1982 |
| How big? | `kelly`: cut for an uncertain average, halved, never below zero | Kelly 1956, [Baker and McHale 2013](https://pubsonline.informs.org/doi/fpi/10.1287/deca.2013.0271) |
| Same risk every day? | `steady_size`: volatility targeting | [Moreira and Muir 2017](https://www.nber.org/papers/w22208.pdf) |
| How bad can a trade or a year be? | `tail`: value at risk and expected shortfall; `ruin`: past days drawn at random against the 6% limit | textbook |
| What does trading cost? | `impact`: square-root law | [Latent order book](https://arxiv.org/pdf/1802.06101) |
| Which agent helps? | `skill` (information coefficient), `blend`, `looks_needed` | Grinold and Kahn, fundamental law |

## What was checked

**Movement forecast** (`vol_check.py`, 4,274 days, 2010 to 2026, four models written down first, each day forecast only from days before):

| Model | Average loss (lower is better) | Since 2024 | t against the team's 14-day figure |
|---|---|---|---|
| Team's 14-day | 0.576 | 0.548 | |
| EWMA | 0.502 | 0.549 | 4.0 |
| HAR | 0.419 | 0.428 | 8.7 |
| **HAR and VIX (used)** | **0.361** | **0.387** | **10.4** |

On plain squared daily moves, which no model was fitted to, the last one also wins (t 8.0). This is a better forecast of *how much*, not of *which way*.

**Steady-risk size** (`size_check.py`, the 681 past big-size trades, used prices, one setting tried, not in force):

| 2020 to 2026 | Average size | Average trade | Worst fall | Attempt fails within a year |
|---|---|---|---|---|
| Same size every day (in force) | 1.90 | +$32 | $11,503 | 46% |
| Steady risk | 1.73 | +$32 | $10,158 | 29% |
| Same size, but as small as steady risk on average | 1.73 | +$29 | $10,483 | 38% |

So about half of the gain comes from simply being smaller. Since 2024 the average trade was +$3 against +$9, within luck. It creates no edge.

## Limits

- The past trades come from prices already used to choose the rules, so their average is flattering.
- `ruin` draws days independently; losing streaks that hang together would make it worse.
- The 10:00 to 11:00 movement is scaled on about 60 stored days. Squared 5-minute moves gave a figure 27% too low, so the move itself is used.
- The square-root law is for large orders. At about 260 SPY shares it overstates the push, so the cost is an upper estimate. The team charges 1 cent a share a side; the past lists charge more.
- The strategies in `crowd` overlap, and have different exit times.
- Agent scores need at least 100 looks; a skill of 0.05 needs about 1,600 to show.

Left out: pairs trading, factor models, market making and option pricing. They need many markets, options or an exchange's order book, and the team trades only SPY.
