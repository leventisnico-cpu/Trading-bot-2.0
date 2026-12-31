# Copy of a public S&P 500 day trader: result

Verdict: **did not pass.** The rule was written and committed before this single run (RULES.md).

| Period | Trades | Won | Average R | t | $100k account at 1% risk | Largest fall |
|---|---|---|---|---|---|---|
| Oct 2022 to Dec 2025 (the test) | 715 | 17% | +0.058 | 0.56 | -19.2% | 32.1% |
| 2023 | 257 | 16% | -0.007 | -0.05 | -10.1% | 12.4% |
| 2024 | 214 | 19% | +0.360 | 1.46 | +16.5% | 9.4% |
| 2025 | 220 | 15% | -0.255 | -1.95 | -29.3% | 30.9% |
| 2026 (rule was read from these trades) | 279 | 21% | +0.053 | 0.30 | +6.2% | 11.6% |

The pass mark was t of 2 or more. Average R and the account can disagree because positions stop at 4 times the account.

- Match with the trader: on the 74 days and sides they traded in 2026 (from January 20), the copy traded 64.
  It also traded about 100 they skipped. Shared days averaged +0.29 R, the others -0.02 R (picked by hindsight, 2026 only).
  So how they choose days is the missing part, and their public trades did not reveal it.
- The trader's own record, as Collective2 shows it (hypothetical results): +10.3% a year since September 2022,
  largest fall 20.5%, but -6.0% in 2025 and -2.0% in 2026.
- TradingView, strategy "Copied SPY trader (Claude test)", 5-minute SPY, June 22 to December 30, 2026 (all it loads):
  +11.67%, largest fall 12.67%, profit factor 1.29, 219 trades. This test gives +8.4%, 11.6% and 151 trades for the
  same months. TradingView also counts empty trades, where a candle opens beyond the stop, as entry and exit at one price.

Run: `python3 -m research.spy_trader_copy.run out.csv SPY-5m-a.csv SPY-5m-b.csv` (Astral 5-minute SPY exports).
