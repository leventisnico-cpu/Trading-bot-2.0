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
