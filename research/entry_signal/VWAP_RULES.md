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
