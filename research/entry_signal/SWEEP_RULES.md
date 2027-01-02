# Are our breakouts caught in liquidity sweeps?

Written on 2027-01-02, before any run. Nico, watching the replay of our half-hourly breakaway trades: "you're getting
liquidity sweeped and shorted". A sweep: price breaks a level, triggers the orders behind it, and snaps back.

**Trades looked at.** The team's half-hourly breakaway, entries at 10:00 and 10:30, out by 11:00, without quiet days and
without gap-and-go days (team/breakaway.py, playbook.py, big.py), rebuilt on SPY 1-minute prices from 2005 to 2026-04-09
(end of the free file) and compared with BIG11.csv. Costs 1 cent a share a side.

**The line** of a trade is what it had to close beyond: for a long the higher of the usual band and the day's
average price, for a short the lower.

## Part 1, what happens (description, no rule)

- Snapped back: a 5-minute close back behind the line within 15 minutes of the entry. How often, and what those
  trades made against the others.
- Is that more than chance? The same minute moves after the entry, each with a random sign, 200 times. If sweeps hunt
  our entries, the real share is clearly higher than this.
- Average move after the entry before costs. If breakouts were mostly sweeps, it would be below zero.
- That a trade which snaps back does worse is true by construction and explains nothing by itself.

## Part 2, three fixes, one setting each

- **F1, skip it.** Levels where stops sit: yesterday's high and low, and the high and low before the open (4:00 to
  9:29). Skip a long if the price since 9:30 has been above such a high but the look closes back below it; the mirror for a short.
- **F2, wait for it to hold.** At a signal do nothing. If the next 5-minute bar also closes beyond the line, enter at
  the next price (10:05 or 10:35). If not, no trade until the next look. Exits as now.
- **F3, trade the reversal.** After a signal, if one of the next three 5-minute bars closes back behind the line, take
  the other side at the next price, out at 11:00. First signal of the day only. The breakout itself is not traded.

Marks. F1 and F2: after costs, better than the present rule with t of 2 or more (daily difference) **and** t of 2 or
more by themselves, on 2005 to 2019 and again on 2020 to 2026-04. F3: t of 2.5, then 2. All these prices have been used for
other rules, so even a pass is only a candidate: it needs the Monte Carlo and then new days. 3 tries, project total about 264.
No other level, wait or window is tried afterwards.

## Results (run once, after commit 5135f15)

The rebuilt trades match the team's list: 293 of its 310 trades to 2026-04-09, and 295 in all here since 2020.
The free minute prices end on 2026-04-09, so the newest part of the replayed 100 trades is not covered.

| | 2005-2019 | 2020 to 2026-04 | of which 2024 on |
|---|---|---|---|
| Trades | 636 | 295 | 103 |
| Snapped back within 15 minutes | 37.9% | 34.6% | 32.0% |
| The same by chance | 37.3% | 37.8% | 36.5% |
| Losers that snapped back | 49% | 54% | 54% |
| Move before costs | -2.89 bp (t -2.35) | +0.80 (t 0.37) | +1.13 (t 0.35) |

After costs, t by day in brackets:

| | 2005-2019 | 2020 to 2026-04 | of which 2024 on |
|---|---|---|---|
| Now | -4.31 bp (-3.50) | +0.35 (0.16) | +0.78 (0.24) |
| F1 skip | -4.79 (-3.66) | +0.25 (0.11) | +1.53 (0.45) |
| F2 wait | -5.88 (-4.43) | +0.78 (0.36) | +0.50 (0.17) |
| F3 reversal | +2.15 (1.21), 289 trades | +3.63 (1.11), 131 trades | +6.93 (1.49), 45 trades |

- The snap-backs are real and sit in half of the losing trades, but they come as often as chance alone would give. Nothing
  here shows that our entries are hunted.
- F1 and F2 do not beat the present rule in either period (t of the difference between -0.27 and 0.22). **Failed.**
- F3 is above zero in every period and is the only one pointing the right way, but it misses its mark by far. **Failed.**
  At about 20 trades a year new days could not prove it within any useful time.
- The breakaway with the 11:00 exit lost on 2005 to 2019 even before costs, and made nothing since 2020. The published rule holds
  until the close; its past gain (+2.4 bp, t 3.15, 2005 to 2023) came with that exit, and was gone from 2024 on.

Nothing passed, so nothing went through the Monte Carlo.
