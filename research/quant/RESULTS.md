# Multi-asset trend plus index dip-buying: result

**Verdict: NOT PROVEN.** The primary version missed two of the three in-sample
marks on its single run (2001-2012). The later periods were not opened and no
rule was changed. Rules were committed first, in `426640b`.

| pass mark | needed | got | |
|---|---|---|---|
| Sharpe after costs | 0.40 | 0.37 | missed |
| worst fall from a peak | 10% or less | 23.2% | missed |
| both halves make money | yes | +4.3%, +27.5% | met |

| run | return a year | volatility | Sharpe | worst fall | worst day |
|---|---|---|---|---|---|
| P, both together | 2.40% | 7.15% | 0.37 | 23.2% | -2.8% |
| D1, trend alone | 0.53% | 6.76% | 0.11 | 20.9% | -2.8% |
| D2, dip-buying alone | 1.85% | 2.51% | 0.74 | 4.9% | -1.1% |
| D3, P buying at the next open | 1.13% | 7.10% | 0.19 | 25.9% | -2.8% |
| D4, P with doubled costs | -0.94% | 7.15% | -0.10 | 32.3% | -2.9% |

The 95% range for P's Sharpe is -0.23 to 0.96, so it includes no edge at all.
The best of 30 worthless strategies would be expected to show roughly 0.6 over
twelve years, which is more than P shows.

## Funded-account simulation, in-sample

108 monthly starts, 36 months each: 57% passed, 34% broke a loss limit, 8% did
not finish. The median pass took 17 months. Of passed accounts with a full year
after them, 98% survived it with a median return of 6.5%. This simulation was a
pass mark for the out-of-sample period only, and starts one month apart overlap
heavily, so these are few independent cases. With no edge at all, a 10% target
before a 10% loss is reached about half the time.

## Why it failed

Diagnostics run after the verdict, in-sample only. They cannot turn it into a
pass.

- The trend book holds about 1.0 times equity, so the assumed 2.5% financing
  markup costs 2.5% a year. Without the markup, trend alone goes from 0.53% to
  3.08% a year (Sharpe 0.48) and P from 0.37 to 0.74.
- Even without the markup, P's worst fall is 17%, still too deep for a 10% limit.
- 2005 alone lost 15.3%.
- Dip-buying looks best, but it depends on trading at the same close that gives
  the signal. Buying at the next open instead halves P's Sharpe. It is one of
  five runs here, and a close relative was already rejected in this project.

## Limits

- The 2.5% markup is an assumption, not a quote from a firm.
- Policy rates and dividend yields are rounded yearly figures typed from memory.
- Currency interest is not modelled. Oil uses spot prices, which ignore the cost
  or gain of rolling futures. Index and gold prices come from US funds.
- The four foreign indexes start in 2018, so they play no part in this period.
- Volatility came out at 7.15%, above the 6% trend target, because dip-buying is
  added on top and volatility forecasts lag.

## Reproduce

`python research/quant/backtest.py DATA_DIR is`. `DATA_DIR` needs `fx.csv` and
`brent.csv` (github.com/datasets `exchange-rates` and `oil-prices`, daily files),
`{spy,qqq,dia,iwm,gld}_1d_max.csv` and `{GER40,JP225,UK100,HK50}.cash_D1.csv`.
Prices are not committed. Do not run `oos` or `holdout`: the gate is red.
