# Copying published S&P 500 day-trading strategies (written before the run, 2026-12-30)

Nico, 2026-12-30: S&P 500 only; copy funds and traders who publish their strategies; daily day trades, not buy and hold.

**Prices and periods.** SPY 5-minute bars, 2015-11-17 to 2023-12-29. Held back: 2024-01-01 to 2026-09-30, opened once, only for the
rule with the highest t among those that pass. (2015-2023 was already used for S1's signal, R1 in RULES.md, and for looking at the team's voters.)

**Common to all.** Long and short, never overnight. Decide at a bar's close, fill at the next bar's open, out at 15:55. Numbers come from the
source, or a common textbook value where the source gives none; none is tuned. Size, as in Zarattini: amount traded = 2% / (standard deviation of
the last 14 daily moves), at most 4 times the account. "Range" is high minus low of the regular session.

| | Source | Rule |
|---|---|---|
| S1 | Zarattini, Aziz, Barbon 2024 (Concretum; hedge-fund style paper) | R1 of RULES.md, now with the paper's sizing |
| S2 | Baltussen, Da, Lammers, Martens 2021 (Robeco) | At 15:30 trade in the direction of the move since yesterday's close |
| S3 | Larry Williams, volatility breakout (our reading) | First close beyond today's open plus or minus half of yesterday's range; out on a close back through the open; one trade a day |
| S4 | Toby Crabel, NR7 + opening range breakout (our reading) | Only after a day with the smallest range of 7. First close beyond the open plus or minus the 10-day average of the smaller of (high-open, open-low); out on a close beyond the other side; one trade a day |
| S5 | Pagonidis 2013, internal bar strength, day part only | Yesterday closed in the lowest 20% of its range: long from 9:35. Highest 20%: short |
| S6 | Unger Academy, fade of yesterday's extreme | 15-minute closes: below yesterday's low, then back above it: long to the close. Mirror image short. The latest signal wins |
| S7 | All six as one system | One sixth of the size in each |

**Costs, each side.** 0.6 bp (0.006%). RULES.md used 1 bp. This is a lower bar and it was set after R1 had failed, so it is stated openly: the broker
prices on Nico's PC show a full S&P 500 spread of 1.1 to 1.2 bp in 2021-2023, so half is about 0.6. At 1 bp the result must still be above zero.

**Pass mark.** Average day after costs above zero with t of at least 2.4, above zero in both halves, and above zero at 1 bp.
**Final check** on the held-back prices: above zero at 0.6 bp with t of at least 1.65 and yearly Sharpe above 0.5. Seven more tries, about 98 in all.

**Known beforehand about 2024 on.** Others report S1 weakening: Sharpe 0.39 from May 2024 to March 2026 (github.com/PazSheimy/spy-intraday-momentum-oos),
about zero since 2025 (github.com/giovannibrusco/zarattini-2024-momentum-spy). So that period is not fully unseen for S1 or S7.
Not tested because the full rules are behind a paywall: Concretum's improved opening range breakout and its VIX version.

## Results of the first test, 2026-12-30 (SPY, 2015-12 to 2023, 2,027 days)

Nothing passed. The 2024 to 2026 prices stay closed.

| | Trades | Won | Before costs, a trade | t after costs | A year, after costs | Same at 1 bp | Largest fall | Zero at a cost, each side, of |
|---|---|---|---|---|---|---|---|---|
| S1 | 1,742 | 37% | +2.7 bp | 1.77 | +8.6% | +4.0% | 42% | 1.35 bp |
| S2 | 2,008 | 47% | +1.0 bp | -2.32 | -6.1% | -11.4% | 59% | 0.14 bp |
| S3 | 1,360 | 49% | +2.7 bp | 1.56 | +8.7% | +5.1% | 43% | 1.57 bp |
| S4 | 298 | 53% | +6.7 bp | 1.81 | +4.6% | +3.8% | 9% | 3.05 bp |
| S5 | 1,005 | 48% | +0.9 bp | -0.81 | -5.4% | -7.9% | 87% | below zero |
| S6 | 1,035 | 50% | +0.1 bp | 0.43 | +2.1% | -0.6% | 26% | 0.91 bp |
| S7 | all | | | 0.89 | +2.1% | -1.2% | 20% | 0.86 bp |

"Before costs, a trade" is at constant size; the other figures use the sizing rule and are simple sums, not compounded.
The three breakouts (S1, S3, S4) make money together and the others do not. That is seen afterwards, so it needs prices nobody here has used.

## Second test, on older unused prices (written before downloading them)

SPY 5-minute bars from about the end of 2005 to 2015-11-16. This project has never used them. Rules, sizing and costs exactly as above.
Four tries (about 102 in all): S1, S3 and S4 alone, and S8 = one third of the size in each of the three.
**Pass mark:** t of at least 2.4 after 0.6 bp a side, above zero in both halves, above zero at 1 bp, and above zero without its best year
(2008 could otherwise carry everything). Only the passing rule with the highest t goes on to the final check on 2024-01-01 to 2026-09-30.
The S1 paper covers 2007-2024, so older years are not unseen by its authors. Their choice of numbers may flatter S1 there; S3 and S4 date from
the 1980s and 1990 and have no such problem.

## Results of the second test, 2026-12-30 (SPY, 2005-10 to 2015-11, 2,547 days)

Nothing passed (all rules are run by the script; the registered ones are S1, S3, S4 and S8). The 2024 to 2026 prices stay closed.

| | Trades | Won | Before costs, a trade | t after costs | A year, after costs | Same at 1 bp | Halves, a year | Largest fall |
|---|---|---|---|---|---|---|---|---|
| S1 | 2,319 | 35% | +3.5 bp | 1.90 | +8.1% | +3.5% | +12.2% / +4.1% | 18% |
| S3 | 1,706 | 49% | +2.0 bp | 0.57 | +2.8% | -0.5% | +8.9% / -3.2% | 33% |
| S4 | 375 | 46% | +1.6 bp | 0.23 | +0.5% | -0.2% | +3.5% / -2.4% | 25% |
| S8 | S1, S3, S4 | | | 1.23 | +3.8% | +0.9% | +8.2% / -0.5% | 17% |

S1 is the only one that did about the same on unused prices as before (Sharpe 0.60, then 0.62). S3 and S4 faded, so they were mostly luck.

### S1 on all 18 years together (looked at afterwards, not a registered test)

2005-10 to 2023, 4,080 trades, about one a day, a trade on 61% of days. `s1_all_years.py`.

| Cost, each side | t | Sharpe | A year | Largest fall | Years up | After costs, a trade |
|---|---|---|---|---|---|---|
| 1 cent a share (half the 1 cent spread plus commission) | 2.82 | 0.66 | +9.0% | 39% | 12 of 19 | +2.0 bp |
| 0.6 bp | 2.61 | 0.61 | +8.3% | 46% | 12 of 19 | +2.0 bp |
| 2 cents a share | 0.85 | 0.20 | +2.7% | 79% | 11 of 19 | +0.9 bp |

- These are at the paper's size, on average 2.5 times the account. 2016 and 2017 lost about 20% and 15%.
- Not proven: with about 102 tries the best t by luck alone can be near 3.3. Others report it weak since 2024 (above).
- **At the size a funded account allows** (one eighth: 0.25% / normal daily move, at most half the account) the largest fall was 4.9% and the
  worst day 0.6%, and it made about 1.1% a year. The edge per trade is small: +2 bp against a usual swing of 47 bp.
- 100 trades in a row ended up 58% of the time. Telling this edge from luck on live trades alone would take about 3,000 trades.

## What the team paper trades as version 2: S1

The best candidate, not a proven one. Paper trades from 2026-12-31 on are its first unseen prices.
SPY 5-minute bars, regular session, New York time. u(t) = average over the previous 14 sessions of |close at t / that day's 9:30 open - 1|.
Upper(t) = max(today's open, yesterday's close) x (1 + u); lower(t) = min(today's open, yesterday's close) x (1 - u).
VWAP = running sum of (high+low+close)/3 x volume, over volume, from 9:30.
1. Look only when a half hour has just ended: 10:00, 10:30, ... 15:30. Use the close of the bar that just ended.
2. Close above both upper and VWAP: be long. Close below both lower and VWAP: be short. Otherwise be flat. This is entry, exit and reversal in one.
3. Fill at the next price after the look. Flat at 15:55 (12:55 on 13:00 closes), never overnight.
4. Size, set once at the open: account x 0.25% / (standard deviation of the last 14 daily close-to-close moves), at most 50% of the account.

### Correction, 2026-12-30: afternoons after half days

`usual()` in run.py had no value for the afternoon slots in the 14 sessions after a 1 PM close, so S1 stayed flat on those afternoons. The team's
thread found this. Its version uses the last 14 sessions that had that time of day, which is what the rule above should mean. Rerun that way (`s1_half_day_fix.py`):

| Cost, each side | Trades | t, all years | t 2005-15 / 2015-23 | Sharpe | A year | Largest fall | Years up | After costs, a trade |
|---|---|---|---|---|---|---|---|---|
| 1 cent a share | 4,221 | 3.15 | 1.92 / 2.49 | 0.74 | +10.4% | 40% | 14 of 19 | +2.4 bp |
| 0.6 bp (the test's cost) | 4,221 | 2.93 | 2.20 / 1.86 | 0.69 | +9.7% | 45% | 15 of 19 | +2.3 bp |

At one eighth of the size: +1.3% a year, largest fall 5.0%, worst day 0.6%. The verdict is the same: at the test's cost neither period reaches 2.4.
The mix tests with S1 (S7, S8 and SECOND_RULES.md) were not rerun; none of them came near passing.
