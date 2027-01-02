# Nico's VWAP pullback: rules, written before any run (2026-12-31)

Source: a video by Trader Drysdale on Nasdaq futures, 5-minute chart, passed on by Nico in words and three pictures.
Version 1 of this page was replaced before anything was run, when Nico sent the settings and exits. Nothing was tested in between.

| | Rule | From |
|---|---|---|
| Lines | VWAP of (open+high+low+close)/4, restarted each session (SPY: 9:30), bands at 1 and 2 volume-weighted standard deviations | Nico |
| Rises and holds | Two 5-minute closes in a row beyond the first band, counted from the third bar of the day so that the bands mean something | our reading of "holds"; matches both examples |
| First pullback | A waiting order at the first band; its price is the band at the last finished bar. The first touch fills it, or the open if that is already past it | pictures |
| Stop | Two thirds of the way from the first band to VWAP, fixed at entry | measured from the pictures |
| Long exit | Half off at the second band (it moves along), the other half rides to 11:00 | Nico |
| Stop of the riding half | Moved to the entry price | our choice |
| Short exit | Everything off at the second band | Nico |
| Again | Only after two new closes beyond the band | our choice |
| Time | Out at 11:00 at the latest, last entry in the 10:50 bar | Nico |

When it is unclear which came first inside a bar, the worse one counts: stop before target, and no target in the bar of entry.
A stop jumped over by an open fills at that open.

- **N1 (main):** SPY, out by 11:00. Cost 1.2 bp a trade.
- N2: the same all day, last entry 15:30, out 15:55. To compare only.
- N3: Nasdaq futures as in the video, session from 18:00 the evening before, entries 9:30 to 10:50, out by 11:00. Free 5-minute
  prices reach back only 60 days, so this can show nothing either way. SPY and QQQ are shown for the same 60 days.

Prices: SPY 1-minute bars 2005-01 to 2025-10 from a public GitHub collection (prsdro/spy), made into 5-minute bars and first compared
with a second collection. These SPY years were used to choose other rules, never this one. A pass would be a reason to practise, not proof.
Pass for N1: t of 2 or more, above zero in 2005-2014, 2015-2025 and since 2022, and longs and shorts both above zero. Then the Monte Carlo.
Tries: 2 more, about 213 (N3 is too short to choose anything on).

# Results, 2026-12-31: failed

Changed after the first run: 5-minute bars often hold both the stop and the target, and guessing the order decided the result
(-0.32 R with the worse order, +0.19 R with the better one). So the signals still come from 5-minute bars, but every fill is followed on 1-minute bars. No rule changed.
What is left to guess inside a minute makes almost no difference (last row).

| SPY, 2005-01 to 2026-04, 5,305 days | Trades | Before costs | After 1.2 bp | t | Won | Longs | Shorts |
|---|---|---|---|---|---|---|---|
| **N1, out by 11:00** | 8,456 | +0.03 bp | **-1.17 bp, -0.30 R** | -8.7 | 36% | -1.03 | -1.30 |
| 2005-2014 | 4,046 | +0.25 | -0.95 | -4.5 | 37% | -0.88 | -1.01 |
| 2015-2025 | 4,296 | -0.17 | -1.37 | -8.0 | 36% | -1.18 | -1.55 |
| 2022-2025 | 1,614 | -0.16 | -1.36 | -4.5 | 36% | -1.36 | -1.37 |
| N2, all day | 20,039 | +0.34 | -0.86 | -5.8 | 37% | -0.72 | -0.99 |
| N1, luckiest order inside each minute | 8,453 | +0.08 | -1.12 | -8.3 | 37% | -0.99 | -1.23 |

Before costs the pattern is a coin toss. The typical stop is only 6 bp away, so 1.2 bp of cost is a fifth of the risk.
No Monte Carlo: it did not pass. Not proposed for practice money.

Last 60 days, 5-minute fills, too short to decide anything: SPY -0.8 bp (82 trades), QQQ -1.5 bp (93), Nasdaq futures with the evening
session as in the video +0.3 bp (50, t 0.05), S&P 500 futures -2.4 bp (49).

Data check: the prices equal a second public collection on 257,755 shared 5-minute bars (half are identical, 1 in 100 differs by more
than about 1 bp). The file ran to April 2026, longer than stated above. 2016 misses about 22 days.
Limits: the stop distance and the meaning of "holds" are our reading of the pictures, and long history was only available for SPY, not Nasdaq futures.
Do not search for better settings on these prices. Tries: about 213.
