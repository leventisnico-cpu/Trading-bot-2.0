# Turn of the month: result

**Verdict: NOT PROVEN.** Two of the four in-sample marks were missed on the single
run (2001-2012). 2013 onward was not opened. Rules were committed first, in `980bd75`.

| pass mark | needed | got | |
|---|---|---|---|
| Sharpe after costs | 0.50 | 0.24 | missed |
| worst fall | 10% or less | 11.9% | missed |
| both halves make money | yes | +9.6%, +3.2% | met |
| return per day held beats other days | yes | 3.7 against -0.4 basis points | met |

It made 1.0% a year after costs. The 95% range for its Sharpe is -0.33 to 0.79. With
doubled costs it made 0.4% a year.

The calendar pattern points the right way, but it is too small to pay for the risk.
Policy rates, dividend yields and the financing markup are the same assumptions as in
`research/quant`.

Reproduce: `python research/turn_of_month/backtest.py DATA_DIR is`, with the data folder
described in `research/quant/RESULTS.md`. Do not run `oos` or `holdout`: the gate is red.
