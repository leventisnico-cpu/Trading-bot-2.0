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
