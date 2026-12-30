# S1 on other stock indexes (written before getting any prices, 2026-12-30)

Nico chose "Yes, test other indexes" on 2026-12-30. The team keeps trading only the S&P 500 meanwhile.

**Rule.** S1 of COPY_RULES.md with nothing changed: half-hourly looks, band from 14 sessions (half days handled as in the correction), VWAP, same sizing.
**Markets.** QQQ (Nasdaq 100), DIA (Dow), IWM (small companies, Russell 2000), and SPY for comparison.
**Prices.** 30-minute bars to 2023-12-31, from about 2005. The rule only looks every half hour, so little is lost: VWAP is built from half-hour bars and the last
exit is the 16:00 close instead of 15:55. SPY is run the same way from our 5-minute bars to show how much that changes.
Requests end at 2024-01-01, so 2024 to 2026 stays closed.
**Costs, each side.** The larger of 1 cent a share and 0.6 bp.

**Tests.** Four tries, about 110 in all: QQQ, DIA and IWM alone, and I4 = a quarter of the size in each of the four. I4 is the main one.
**Pass mark.** After costs t of at least 2.4, above zero in both halves, above zero with 0.4 bp more cost a side; I4 must also have a higher Sharpe than SPY alone.
**Final check**, once, on 2024-01-01 to 2026-09-30 for the passing one with the highest t: above zero with t of at least 1.65 and Sharpe above 0.5.

These indexes move together, so four markets are far fewer than four independent tests. Others report S1 weak on SPY since 2024.

## Results (run once, 2026-12-30): all four tries FAILED

Prices: Astral, 30-minute, no missing days against SPY. QQQ traded as QQQQ before 2011-03-23, so those years were fetched under that name (before seeing any result).

| To 2023-12, after costs | SPY (comparison) | QQQ | DIA | IWM | I4, a quarter in each |
|---|---|---|---|---|---|
| t | 3.32 | 1.18 | 0.58 | 1.00 | **2.03** |
| Sharpe | 0.78 | 0.27 | 0.14 | 0.23 | 0.48 |
| % a year, paper's size | +11.4 | +4.0 | +2.0 | +3.5 | +5.8 |
| first half / second half | +12.3 / +10.5 | -6.6 / +14.7 | +6.3 / -2.4 | +7.5 / -0.6 | +6.1 / +5.5 |
| with 0.4 bp more cost a side | +6.6 | +0.2 | -3.1 | -0.1 | +1.5 |
| largest fall, % | 44 | 90 | 46 | 54 | 26 |
| years up | 15/19 | 13/19 | 9/19 | 10/19 | 12/19 |
| before costs, bp a trade | +4.1 | +3.9 | +2.3 | +2.3 | |

- I4 has a smaller fall than SPY alone but misses t 2.4 and has the lower Sharpe, so it fails twice. No final check was run: 2024 to 2026 stays closed.
- The rule makes a little before costs on all four, which supports a small real effect. On the other three, costs take most or all of it.
- SPY is the best of the four, so its own result is probably partly luck.
- QQQ was good only in its second half. Choosing it for that now would be picking after seeing the answer.
- Luck count now about 110. No version with other weights or markets will be tried on these prices.
