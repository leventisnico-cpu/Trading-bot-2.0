# The playbook: which strategy on which day

Written 2026-12-30, before any result was sorted by day type. Nico, the same day: "drill the team on which strategies to use depending on
the day and market".

The kind of day is named at the open, from what is known then. The first that fits counts:

| Day type | When | What the team does today |
|---|---|---|
| News | Fed decision, US jobs report or consumer prices | Version 2. No new trade during a hold (`holds.csv`) |
| Short | The market closes at 13:00 | Version 2, flat at 12:55 |
| Wild | A normal day moves 1.2% or more (last 14 days) | Version 2; the size shrinks by itself |
| Gap | It opens half a normal day or more away from yesterday's close | Version 2 |
| Quiet | A normal day moves less than 0.6% | **Stays out** (since rules version 3, 2026-12-30) |
| Ordinary | None of these | Version 2 |

"Version 2" is the half-hourly breakaway. It is the only strategy with any evidence, so every day type uses it, except quiet days. The name of the day is recorded with every trade (`day_type` in daytrades.csv), so new paper trades build that evidence.

A row changes only when all of this holds:
1. The fast-test thread tests that day type on long price history, with the definitions above fixed beforehand and every try counted
   (six types and each new rule are tries).
2. The difference holds in both halves of the history, and not only in the best of six.
3. The change is written here first. It is then a new version of the rules, and the count of trades starts again (`boss/RULES.md`).

The market is the S&P 500 (SPY). Others are added here only after the same strategy is tested on them and Nico agrees.
The 13 quant models Nico sent (2027-01-02), who owns each and what it may be used for: `MODELS.md`. None of them adds, blocks or turns a trade.

Before 10:00, after 15:30 and overnight the team stays out, always.

## Drills

`python3 team/playbook_drill.py /mnt/project-files/team/ OUT.csv` goes through stored past days: name the day at the open, follow the playbook, write down the
result. Drills use prices that are already used up. They are practice, never proof, and never enter the live record.

### First drill, 2026-12-30: 45 days, October 26 to December 30, 2026

| Day type | Days | Trades | Result after costs on $100,000 |
|---|---|---|---|
| Wild | 32 | 25 | +$745 |
| Ordinary | 5 | 9 | +$597 |
| Short | 2 | 1 | +$24 |
| News (Fed days only, past report dates are not stored) | 2 | 2 | -$163 |
| Gap | 4 | 5 | -$176 |
| Quiet | 0 | 0 | |

42 trades are far too few to choose by, so the playbook did not change.

### Long test by day type, 2026-12-30 (`research/fast/DAYTYPE_RULES.md`, PR 20)

SPY, October 2005 to 2023, definitions unchanged, real report dates. Average per day after costs at the paper's size, and t against all other days (bar: 2.64,
same direction in both halves):

| Type | A day | t | Decision |
|---|---|---|---|
| News | -0.1 bp | -1.15 | Unchanged |
| Short (35 days) | +1.8 bp | | Unchanged |
| Wild | +4.4 bp | 0.31 | Unchanged |
| Gap | +13.0 bp | 3.43 | Its best days. Unchanged: a larger size was not tested |
| Quiet | -9.7 bp | -3.95 | Stay out |
| Ordinary | +3.7 bp | 0.00 | Unchanged |

No other tested strategy passed on any type, so nothing replaces it on quiet days. Leaving quiet days out was chosen on the same prices it is
measured on, so expect less than the test shows. The final check on 2024 to
September 2026 went the other way: quiet days made money (+17.8 bp on 77 days, within luck). The row stays, because one reversal within luck supports no switch
either, but the case for it is weak.
