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
