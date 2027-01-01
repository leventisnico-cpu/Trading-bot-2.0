# Which strategy on which day and in which market (written before the run, 2026-12-30)

Nico, 2026-12-30: "drill the team on which strategies to use depending on the day and market". Read as: kinds of day, known before the first trade
at 10:00, when S1 (COPY_RULES.md) should or should not be traded, and which index to trade that day.

**Prices.** SPY 5-minute bars 2005-10 to 2023-12 for D1 to D6; the 30-minute bars of INDEX_RULES.md for M1. S1's total on these years is known. How it splits
by kind of day has not been looked at. 2024-01-01 to 2026-09-30 stays closed.
**S1** is unchanged: same signal, sizing, costs (the larger of 1 cent a share and 0.6 bp a side). A day type only decides whether it is traded.

| | Kind of day, known by 9:30 | Trade S1 | Why |
|---|---|---|---|
| D1 | Wild: standard deviation of the last 14 daily moves above its median of the last 252 sessions | on wild days | Zarattini et al. report better results when VIX is high |
| D2 | Big gap: today's open is further from yesterday's close than the average of the last 14 gaps | on big gaps | Overnight news starts trends |
| D3 | News: scheduled Fed decision (federalreserve.gov), US jobs report or consumer prices (release dates from bls.gov) | not on news days | Moves jump and turn |
| D4 | Quiet yesterday: yesterday's high-low range below the average of the 14 sessions before it | after a quiet day | Crabel: wide days follow narrow ones |
| D5 | At least three of the four above in favour | then only | Playbook of all four |
| D6 | D1 | S1 on wild days, F4 of SECOND_RULES.md (trade back to the open) on calm days | Trend when wild, reversal when calm |
| M1 | The index, of SPY, QQQ, DIA, IWM, whose gap is largest against its own average of the last 14 | S1 in that index only | "In play" idea of Zarattini and Aziz |

**Pass mark.** After costs: t of at least 2.4; above zero in both halves; above zero with 0.4 bp more cost a side; a higher Sharpe than plain S1 in both halves, counting
days out as zero; and the gain itself must be real, with t of at least 2.4: for D1 to D5 the average of traded days minus skipped days, for D6 and M1 the
daily difference from plain S1. Without that last one, any part of S1 that happened to be lucky would pass.
**Final check**, once, for the passing one with the highest gain t, on 2024-01-01 to 2026-09-30: above zero with t of at least 1.65, Sharpe above 0.5 and above plain S1.

## Added before the run: the team's own six kinds of day

From `team/PLAYBOOK.md` (branch claude/project-thread-lhik0b, commit 96210e1), definitions unchanged; the first that fits counts: news (as D3), short (13:00 close),
wild (standard deviation of the last 14 daily moves 1.2% or more), gap (open at least half of that away from yesterday's close), quiet (under 0.6%), ordinary.
- **S1 by type**, six tries: a type counts as different only if S1's average there differs from all other days with t beyond 2.64 either way (5% shared over six), in the
  same direction in both halves. Worse and below zero in both halves: stay out. Otherwise the row stays S1.
- **Another strategy by type**, 30 tries: S3, F1, F2, F3, F4 on each type. It replaces S1 there only if its average after costs has t of at least 3.2 (5% over 30), is above zero in
  both halves, and is above S1's on those days.

7 + 6 + 30 = 43 tries, about 153 in all. No threshold will be changed after the run. Whatever fails goes into the team's playbook as "makes no proven difference".

## Results (run once, 2026-12-30)

**D1 to D6 and M1 all failed.** Sharpe of plain S1 on the same days 0.67 (M1: 0.78).

| | Traded days | Sharpe | t of the gain (needs 2.4) |
|---|---|---|---|
| D1 wild only | 48% | 0.45 | -0.34 |
| D2 big gap only | 41% | 0.78 | 2.02 |
| D3 no news days | 88% | 0.71 | 1.15 |
| D4 after a quiet day | 58% | 0.75 | 0.71 |
| D5 three of four | 45% | 0.70 | 0.85 |
| D6 S1 when wild, fade when calm | all | 0.26 | -1.56 |
| M1 index with the biggest gap | all | 0.40 | -2.23 |

**S1 by the team's kinds of day**, basis points a day after costs:

| | Days | S1 | First half | Second half | t against other days (needs 2.64) | Playbook |
|---|---|---|---|---|---|---|
| News | 529 | -0.1 | -1.2 | +0.9 | -1.15 | no proven difference: S1 |
| Short | 35 | +1.8 | -1.8 | +5.6 | -0.74 | too few days: S1 |
| Wild | 989 | +4.4 | +7.4 | +1.1 | 0.31 | S1 |
| **Gap** | 1,053 | **+13.0** | +11.2 | +14.5 | **3.43** | S1, its best days |
| **Quiet** | 616 | **-9.7** | -5.1 | -13.4 | **-3.95** | **stay out** |
| Ordinary | 1,116 | +3.7 | -0.2 | +8.4 | 0.00 | S1 |

None of the 30 replacements passed (best: S3 on gap days, t 2.67, below S1 there). So nothing earns money on quiet days and staying out is the answer.

**S1 without quiet days (S1Q), 2005 to 2023:** t 4.05 against 2.68, Sharpe 0.95 against 0.63, largest fall 19% against 45%, average year +12.2% against +8.8%, 14 of 19 years up.
These figures are flattered, because the choice was made on the same prices. The quiet-day difference is strong enough to survive a correction for all 153 tries
(about 1% by luck), but most of it comes from 2006, 2014, 2016, 2017 and 2021.
**S1Q waits for the final check** on 2024-01-01 to 2026-09-30, which is opened once, after the wider search of WIDE_RULES.md has chosen what else goes in.
