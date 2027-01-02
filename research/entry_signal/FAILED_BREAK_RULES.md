# Learn what a failing breakout looks like, and take the other side

Written on 2027-01-02, before any run. Nico: "I'm not saying skip the sweep, I'm saying learn from your mistakes,
patternise when it's about to happen and take advantage of it".

**Breaks studied.** SPY, 5-minute bars from 9:30, 2005 to 2026-04-09. Levels where orders sit: yesterday's high and low, the
high and low before the open (4:00 to 9:29), the high and low of the first 15 minutes (from 9:45), and the
breakaway's own line (SWEEP_RULES.md). A break of a high, mirror for a low. Breaks of several levels by one bar are one event.

Two moments to act, both at the next minute's price and never after 10:45:

- **B, as it breaks:** a bar closes above the level, the bar before did not. Question: will this one fail?
- **S, as it snaps back:** price was above the level in this bar or closed above it in the bar before, one of the four
  closes before was not above it, and this bar closes back below. Question: will the reversal go on?

The trade is always against the break, out at 11:00, one a day, cost 1 cent a share a side.

**What is known at that moment:** how far price went beyond, where the bar closed against the level and in its own
range, how many of the last bars were beyond, volume of the bar and of the last three against the usual at that time,
time of day, the gap, the move since the open, distance from the average price, the range so far against the
usual, the size of a normal day, yesterday's and the last five days' move, the range before the open, which
levels and how many, and how many breaks there were on that side today. Direction-dependent inputs count toward the break.

**Learning.** The two models of NEXT_RULES.md with the same fixed settings, trained each January on all earlier years.
The target is the gain of the reversal to 11:00 in normal days. Trade the day's first break whose forecast is above zero and
in the top third of the last 250 forecasts.

**Judging.** First 2013 to 2019 (learned from 2005 on): t of 2 or more after costs, by day. Only what passes is
run on 2020 to 2026-04, where it needs 2 again. Also shown without a mark: every first break of the day traded
blindly (B0, S0), to see what the learning adds. Then the Monte Carlo, then new days. These prices have served other tests, so a pass is a candidate.

6 tries (B and S; blind, line, trees), project total about 270. No level, time, threshold or exit is changed afterwards.

**The pattern in words.** For each input: failed breaks against the ones that ran, 2005 to 2012, and whether the difference
has the same sign on 2013 to 2019. An input counts as part of the pattern only with t of 3 or more first and 2 or more after.

## Results (each period run once, after commit d6fa2ae)

2013 to 2019, each year forecast from earlier years only, 1 cent a share a side:

| | trades | won | before costs | after | t |
|---|---|---|---|---|---|
| B0, every first break, blind | 1,706 | 48% | +0.32 bp | -0.60 | -0.90 |
| **B, line model** | 979 | 51% | +2.96 | **+2.03** | **+2.32, passed** |
| B, tree model | 821 | 52% | +2.22 | +1.30 | +1.42 |
| S0, every first snap-back, blind | 1,664 | 48% | +0.79 | -0.13 | -0.19 |
| S, line model | 1,136 | 50% | +2.47 | +1.55 | +1.91 |
| S, tree model | 888 | 50% | +1.68 | +0.76 | +0.85 |

2020 to 2026-04-09, only the one that passed:

| | trades | won | before costs | after | t |
|---|---|---|---|---|---|
| B, line model | 876 | 50% | +1.12 bp | +0.66 | **+0.49, failed** (needs 2) |

**Verdict: failed, but the best lead on SPY so far.** All four learned versions were above zero on years they had not seen and beat blind
trading. The one that passed kept a third of its gain afterwards, far too little to tell from luck. 2025 (-2.9 bp) and early 2026 (-12.6, 35 trades) lost.

**The pattern.** Breaks fail half the time (50%), and no single input met the mark for both periods. Together, the line model
bets against breaks that go against the morning's direction (gap and move since the open), close only just beyond the level, and come when
SPY moves a lot. Breaks of the first 15 minutes' range tend to run, not fail, after a snap-back (t -2.5 and -2.6).

**Afterwards, for description only.** Buying failed breaks of lows did better than shorting failed breaks of highs: +3.3 and +1.2 bp in
2013 to 2019, +1.2 and +0.3 since 2020. Not a new rule.

**Monte Carlo** (1.9 times the account, reshuffled days since 2020): typical year +1.5%, bad year -12%, 72% chance of a 6% fall within a year, +10% before
-8% in 54% (no edge: 43%). From 2013 on, which includes the years it was picked on: +3.6%, 49%, 74%.

**Proving it live** would take about 1,500 trades at the average gain since 2013 (+1.4 bp, swings of about 30 bp), or roughly ten years at 140 a year.

# Second round: can it earn more than $13 a trade?

Written on 2027-01-02, before any run of it. Nico on the +0.66 bp since 2020 ($13 at $190,000): do better. Start: B with the line model, nothing in the
learning changed. Four variants, one setting each:

- **V1, strongest only:** forecast in the top tenth of the last 250 instead of the top third.
- **V2, target and stop:** out at a gain of 0.5 or a loss of 0.25 of a normal day, at 11:00 at the latest. Followed on 1-minute bars; if
  both are touched in one minute, the stop counts.
- **V3, the Nasdaq does not go along:** only when the Nasdaq 100's bar has not closed beyond its own high (low) of the day so far.
- **V4:** V1 and V2 together.

**Picking:** SPY 2013 to 2019 (V3 from 2016, when the Nasdaq prices start). The variant with the highest t, if it is 2 or more and its average is above the
starting version's on the same days. If none, the round ends there.

**Judging, one run of the picked variant only, on prices this idea has never seen:**

1. SPY 2000 to 2004, never opened by anyone in this project. The model is learned on 2005 to 2019; 1 cent a share a side.
2. Nasdaq 100, 2020 to 2026-04, same model learned on SPY, SPY in the Nasdaq's place for V3, 1 bp a trade. The Nasdaq moves closely
   with SPY, so this is only half a new test. V3 cannot use check 1 and would rest on check 2 alone.

**Mark:** average above 0.66 bp after costs in each check, and t of 2 or more with all trades of both checks together. SPY 2020 to 2026 is shown too, but it has
been opened and decides nothing. 4 tries, project total about 274.

## Results of the second round (rules in commit 7ba396d; each step run once)

**Picking, SPY 2013 to 2019, after costs:** now +2.03 bp (t 2.32, 979 trades); V1 **+3.21 (t 2.12, 393)**; V2 +0.10 (0.13); V4 +1.48 (1.19).
From 2016: now +1.59 (1.28), V3 +1.09 (0.73). Only V1 met both conditions. A target and a stop took the gain away, and the Nasdaq filter did not help.

**Judging V1:**

| | trades | won | before costs | after | t |
|---|---|---|---|---|---|
| 1. SPY 2000 to 2004, never opened before | 288 | 53% | +5.81 bp | +3.96 | +1.47 |
| 2. Nasdaq 100, 2020 to 2026-04 | 333 | 52% | +6.67 | +5.67 | +2.05 |
| **Both checks together** | 621 | | | **+4.87** | **+2.52, passed** |
| SPY 2020 to 2026-04 (opened before, decides nothing) | 361 | 53% | +3.31 | +2.84 | +1.41 |

**V1 passed its written mark: the first entry in this search to do so.** On SPY since 2020 that is +$54 a trade at $190,000 against +$13 before, at 58 trades a
year; an average win is $521, an average loss $470.

Checks afterwards (`v1_checks.py`), none used to change anything:

- Entering one or two minutes later keeps the gain (SPY since 2020 +2.8 and +2.2 bp; 2000 to 2004 +4.0 and +4.1). Doubling the costs leaves +2.1 to +4.7 bp.
- Without the five best trades it is still above zero in every sample (+1.1 to +2.9 bp).
- SPY in the years not used for picking V1 (2000 to 2004 and 2020 on): 649 trades, +3.3 bp, t 2.0.
- It is the other side of the team's breakaway: on the 102 days when both trade, their results run opposite (-0.64).

**Monte Carlo**, SPY since 2020 at 1.9 times the account: typical year +2.8%, bad year -5.5%, 22% chance of a 6% fall within a year (no edge: 41%), +10% before -8%
in 83% (no edge: 41%).

**What speaks against it:** about 274 tries have been made in this project, and the best of many always looks good. SPY alone stays below t 2 in each
single period. The Nasdaq check covers the same years as SPY. 2025 (-3.4 bp) and early 2026 (-6.9, 10 trades) lost. So: a candidate for practice money, not proof. Nothing is tuned further.

**New days, seen while testing the recorder (44 sessions, 2026-10-28 to 2026-12-31).** Frozen model, nothing adjusted:
21 trades, -$219 on average at $190,000 (about -12 bp), total -$4,600. Few trades, but with 2025 and early 2026 the 86 trades since the start of 2025
lost roughly $110 each. The past gain may be fading.
