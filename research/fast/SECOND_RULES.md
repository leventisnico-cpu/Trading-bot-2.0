# A second S&P 500 day trade that wins when S1 loses (written before the run, 2026-12-30)

S1 (COPY_RULES.md) earns when a move from the open keeps going and loses when it turns back. So the partner should bet on moves turning back.

**Prices.** SPY 5-minute bars, 2005-10 to 2023-12. These years were used for S1 to S8, not for the rules below; S5 and S6 (also reversal bets) are known
to have failed there. 2024-01-01 to 2026-09-30 stays closed and is opened once, only for the passing rule with the highest t.
**Common.** As in COPY_RULES.md: decide at a bar's close, fill at the next open, flat at 15:55, same sizing, long and short. No number is tuned.

| | Source | Rule |
|---|---|---|
| F1 | Overnight-intraday reversal (Della Corte, Kosowski, Wang; also quantreturns), there across many markets, here on one | From 9:35 to the close, trade against the move from yesterday's close to today's open |
| F2 | Session gap fade (TradingView, SP500 Session Gap Fade) | Only if today opens above yesterday's high or below its low: from 9:35 trade back towards yesterday's close. Out at that price, or after an equal move the wrong way |
| F3 | VWAP band reversion (common trader rule; band of 2, stop at 3, our values) | From 10:00 to 15:30: a close more than 2 standard deviations (volume weighted, since 9:30) from VWAP: trade back to VWAP. Out at VWAP or beyond 3. A new trade only after price has been back inside 2 |
| F4 | Our own mirror of S1 | At the half-hour looks, while price is inside S1's band but over half way to its edge (measured from the open): trade back towards the open. Out when price reaches the open, or leaves the band |

**Pass mark**, after 0.6 bp a side: t of at least 2.4; above zero in both halves; above zero at 1 bp; above zero on average on the days S1 loses; and half S1
plus half this rule has a higher Sharpe than S1 alone. **Final check:** above zero with t of at least 1.65 and Sharpe above 0.5. Four tries, about 106 in all.
