# Quant fund formulas next to the team's trades

Nico, 2026-12-31: "build and implement hedge fund quant formulas". These are the published formulas funds use to measure movement, size, risk and cost.
The entries, exits and records of the team do not change because of them, and none of them makes a losing rule win.
**One of them sets something:** from 2027-01-04 the steady-risk size is the size of each big paper trade (Nico chose it on a decision card, 2026-12-31, after seeing the table below).
The report writes it once a day before the 10:00 look to `quant-desk/sizes.csv` and never changes it. A day without a row is traded at 1.9.

`python3 -W ignore quant_desk/report.py /mnt/project-files/` reads the team's files and writes `team/quant.json` (and its own `quant-desk/views.csv` and `sizes.csv`).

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
| Which agent helps? | `skill` (information coefficient), `looks_needed`; `agree`: every view counts the same | Grinold and Kahn; DeMiguel, Garlappi and Uppal 2009 |

## Who confirmed them

Nico, 2026-12-31: "use proven formulas that were revised by 3rd parties and implement them". Read as: checked by people other than the authors. "Read" says what was opened.

| Formula | Checked by others | Held up? | Here |
|---|---|---|---|
| HAR movement forecast (Corsi 2009) | [Pollok](https://arxiv.org/pdf/2506.07928): 1,078 US companies, 1993 to 2019 | Yes, hard to beat | Used; also won on our own check |
| VIX beside past movement | [Bekaert and Hoerova 2014](https://econpapers.repec.org/RePEc:eee:econom:v:183:y:2014:i:2:p:181-192) compare many such models (abstract read) | Our own check is the main evidence | Used |
| Range-based daily variance (Garman and Klass 1980) | [Molnar 2012](https://econpapers.repec.org/RePEc:eee:finana:v:23:y:2012:i:c:p:20-29) (abstract read) | Yes, much more precise than closing prices, still noisy | Used |
| Square-root cost law | [Sato and Kanazawa](https://arxiv.org/abs/2411.13965): every account on the Tokyo exchange, eight years | Yes | Used, as an upper estimate |
| Smaller bets when unsure (Kelly) | Mathematics, plus Baker and McHale's own tests. No outside replication was found | Partly | Used only as a warning; it says 0 |
| Steady-risk size (Moreira and Muir 2017) | [Harvey and others](https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf): fewer extreme losses in 60+ markets, US stocks' Sharpe 0.40 to about 0.5. [Cederburg and others 2020](https://econpapers.repec.org/RePEc:eee:jfinec:v:138:y:2020:i:1:p:95-117): no reliable gain in return over 103 strategies. [Bongaerts and others 2020](https://rpc.cfainstitute.org/research/financial-analysts-journal/2020/conditional-volatility-targeting): larger falls in four countries | **Mixed**: calmer, not richer | Used, chosen by Nico |
| Best weights for each opinion (Grinold and Kahn) | [DeMiguel and others 2009](https://econpapers.repec.org/RePEc:oup:rfinst:v:22:y:2009:i:5:p:1915-1953): none of 14 fitted weightings beat equal weights consistently | **No** | Removed, replaced by equal weights |

### Formulas that say up or down

| Formula | Checked by others | Held up? | Here |
|---|---|---|---|
| Half-hourly breakaway (Zarattini, Aziz and Barbon), **the team's own rule on most days** | [Paz Serpa](https://github.com/PazSheimy/spy-intraday-momentum-oos): Sharpe 1.34 before, 0.39 from May 2024 to March 2026, after costs. [Brusco](https://github.com/giovannibrusco/zarattini-2024-momentum-spy): last two years below zero. [TestedAlpha](https://testedalpha.com/en/research/ssrn-4824172-spy-noise-area-intraday-momentum): -8.1% from September 2025 to August 2026 | **Real once, faded since** | Same as our own final check |
| First half hour predicts the last (Gao and others 2018) | [Temperance Capital](https://temperancecapital.substack.com/p/market-intraday-momentum-replicates): there to 2012, gone 2013 to 2019. [Krueger](https://kruegeralgorithms.com/en/research/intraday-momentum-paper-replication): loses after costs on five indexes, 2015 to 2026 | **No** | Not used; failed here too (W6), and it trades after 3:30 PM |
| Variance premium: VIX against real movement (Bollerslev and others 2009) | [Six countries](https://www.federalreserve.gov/econres/feds/stock-return-predictability-and-variance-risk-premia-statistical-inference-and-international-evidence.htm), partly the same authors | Best over 2 to 4 months | Not used: says nothing about one morning, needs holding |

The replications of trading rules are by independent practitioners, not peer-reviewed. Across finance, published stock-picking effects were
[26 points lower on new data and 58 points lower after publication](https://rpc.cfainstitute.org/research/cfa-digest/2016/06/does-academic-research-destroy-stock-return-predictability-digest-summary),
and most formulas for the direction of the whole market [no longer have support](https://econpapers.repec.org/RePEc:oup:rfinst:v:37:y:2024:i:11:p:3490-3557.).
**No formula was found that says up or down for 10:00 to 11:00 AM on SPY, was confirmed by others, and still works after costs.** The search was short and covers what could be opened, not everything ever written.

## What was checked

**Movement forecast** (`vol_check.py`, 4,274 days, 2010 to 2026, four models written down first, each day forecast only from days before):

| Model | Average loss (lower is better) | Since 2024 | t against the team's 14-day figure |
|---|---|---|---|
| Team's 14-day | 0.576 | 0.548 | |
| EWMA | 0.502 | 0.549 | 4.0 |
| HAR | 0.419 | 0.428 | 8.7 |
| **HAR and VIX (used)** | **0.361** | **0.387** | **10.4** |

On plain squared daily moves, which no model was fitted to, the last one also wins (t 8.0). This is a better forecast of *how much*, not of *which way*.

**Steady-risk size** (`size_check.py`, the 681 past big-size trades, used prices, one setting tried):

| 2020 to 2026 | Average size | Average trade | Worst fall | Attempt fails within a year |
|---|---|---|---|---|
| Same size every day (until 2026-12-31) | 1.90 | +$32 | $11,503 | 46% |
| Steady risk | 1.73 | +$32 | $10,158 | 29% |
| Same size, but as small as steady risk on average | 1.73 | +$29 | $10,483 | 38% |

So about half of the gain comes from simply being smaller. Since 2024 the average trade was +$3 against +$9, within luck. It creates no edge.

**Kelly growth surface** (`kelly.py`, asked for by Nico on 2026-12-31): g(f, p) = p ln(1 + f b) + (1 - p) ln(1 - f), with estimates of p and b, results in R, correlations.
1R is the average loss, because the rules have no fixed stop. Ranges draw whole days again, since trades of one day go together.

| | S&P 500 team since 2024, 11:00 exit | Stock gap fade, October to December 2026 |
|---|---|---|
| Trades, days | 282, 282 | 2,248, 57 (unusually good months) |
| Win rate p | 47.9% (42.2 to 53.9) | 60.1% (50.7 to 66.7) |
| Win divided by loss b | 1.14 (0.91 to 1.42) | 0.88 (0.81 to 1.00) |
| Break-even win rate | 46.8% | 53.2% |
| Best risk by the formula | 2.0% (-14.4 to 15.7) | 14.7% (-4.0 to 30.2), one trade at a time |
| Best risk on the real results | 1.0% | 6.6%, one trade at a time |
| Risk now | 0.41% | 0.08% |

The two-outcome formula overstates the best risk, because real wins and losses differ in size. Two gap-fade trades of one day correlate at 0.04 (0.01 to 0.07), so 24 of them are worth about 13 separate bets.

**Model diagnostics** (`diagnostics.py`, the rest of the image Nico sent on 2026-12-31). They measure trades and never pick one. 1R is the average loss. Trades since 2024 with the 11:00 exit; days without a trade count as 0.

| | S&P 500 team | Stock gap fade | The image (its author's own replay, unchecked) |
|---|---|---|---|
| Trades | 282 | 2,248 | 3,225 |
| Expected result E[R], spread | +0.02R, 1.49R | +0.13R, 1.33R | +0.14R, 1.00R |
| Sharpe, Sortino (a year) | 0.15, 0.24 | 2.46, 4.42 (57 days only) | 2.89, 4.90 |
| t, p-value | 0.26, 0.80 | 1.17, 0.24 (by day) | 7.79, below 0.01 |
| Skew, excess kurtosis (daily) | 1.68, 15.0 | 0.76, 1.97 | 0.11, 0.39 |

The team's daily results do not echo: 2 of 20 lags leave the 95% band, about 1 would by chance. Eight of our rules, daily since 2024: average correlation 0.04. Only gap and go and the breakaway are traded (0.00 with each other); the other six failed their tests.

## Limits

- The past trades come from prices already used to choose the rules, so their average is flattering.
- `ruin` draws days independently; losing streaks that hang together would make it worse.
- The 10:00 to 11:00 movement is scaled on about 60 stored days. Squared 5-minute moves gave a figure 27% too low, so the move itself is used.
- The square-root law is for large orders. At about 260 SPY shares it overstates the push, so the cost is an upper estimate. The team charges 1 cent a share a side; the past lists charge more.
- The strategies in `crowd` overlap, and have different exit times.
- Agent scores need at least 100 looks; a skill of 0.05 needs about 1,600 to show.

Left out: pairs trading, factor models, market making and option pricing. They need many markets, options or an exchange's order book, and the team trades only SPY.
