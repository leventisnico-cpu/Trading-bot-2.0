# TJR's entry inside the team

Nico, 2026-12-31: "use tjr entry again". The team takes TJR's entry on SPY from Monday, January 4, 2027. Practice money
only. Written before the past trades were counted under these rules. No rule changes because of results.

1. **Signal.** The frozen rules in `tjr_rules.py`: a copy of FTMO-TRADING-BIT `research/tjr/rules.py`, with `fresh_break` on,
   as in the earlier paper trades. Price sweeps an earlier high or low, turns on the 5-minute chart on both indexes,
   pulls back and turns again on the 1-minute chart. It reads S&P 500 and Nasdaq 100 futures, nights included.
2. **Target.** The first listed target at least 1.5 times as far as the stop. Without one there is no trade.
3. **Trade.** SPY, long or short, in the direction of the signal, whichever of the two indexes gave it. Entry at the next
   minute's open, from 9:30 to 10:30 AM. At most one a day.
4. **Exit.** When the index of the signal reaches its stop or its target, SPY is closed at the end of that minute. Once the
   first listed target trades, the stop moves to the entry. Everything is closed at 11:00 AM (Nico's order).
   A minute that holds both the stop and the target counts as the stop.
5. **Size.** At most 0.5% of the account lost at the stop, and never more than the day's size of the big trade.
6. **Pauses.** No entry during a news hold in `holds.csv`. After a contract change in the futures (a jump of 0.6% or more from one
   minute to the next while SPY did not move that much) the rules start again from the first bar after it.
7. **Record.** Its own $100,000 practice account in `/mnt/project-files/team/tjr/`. It is never added to the big trades or
   to version 3, and never counts for going live. A 6% fall from its best ends it; then the boss decides what replaces it.

Known before the start: TJR's entry lost in both earlier tests. 81 trades in 2020 to 2023 lost 0.23R on average, and 14
trades from June to November 2026 lost 0.57R on average.

Counted afterwards, same day, with SPY's own prices and the 11:00 AM exit: 100 trades, +$12 on average after costs (t 0.28, no
proof). 2020 to 2023: 81 trades, +$24. June to December 2026: 19 trades, -$41 (9 of them from index prices). In a Monte Carlo +10% came
before -8% in 72% of runs, against 42% without an edge. Script and trades: `/mnt/project-files/quant-research/monte-carlo/tjr/`.
