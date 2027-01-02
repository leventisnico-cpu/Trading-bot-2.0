# Second opinion from Goldman Sachs' gs-quant

`pip install -e ".[goldman]"`, then `python3 research/gs_check/check.py crypto` or `credit`.
No Goldman login is needed. Their data, pricing and risk models do need one, and Goldman offers
those to institutional and professional clients only.

Trades, cash, costs and daily values are kept by Goldman's backtest engine instead of ours. For
crypto the signals are also worked out again with Goldman's functions.

## Results, 2026-12-29

| Test | Period | Sharpe, ours / Goldman | A year | Worst fall |
|---|---|---|---|---|
| Crypto trend | 2015-10 to 2019 | 1.78 / 1.78 | 8.1% / 8.1% | 5.6% / 5.6% |
| Crypto trend | 2020 to 2023 | 1.56 / 1.56 | 9.2% / 9.2% | 7.3% / 7.3% |
| Crypto trend | 2024 to 2026-12-28 | 0.39 / 0.39 | 1.8% / 1.8% | 7.7% / 7.7% |
| Credit warning (failed) | 1994 to 2012 | 0.68 / 0.68 | 2.8% / 2.8% | 8.2% / 8.2% |

The largest gap on any day was 0.0005% of the account. This shows our arithmetic is right. It does
not make a strategy better, and it cannot find faults in the prices or the idea. `tests/test_gs_check.py`
shows that the comparison does catch peeking a day ahead and forgotten costs.
