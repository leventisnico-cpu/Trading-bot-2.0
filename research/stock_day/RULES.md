# Day trading many large stocks at once: rules, written before the test

Why: every S&P 500 chart rule in this project has failed. The strongest published day-session pattern is not
on the index but between stocks. Lou, Polk and Skouras ("A tug of war", 1993-2013): stocks that did well
during the day last month keep doing well during the day (2.4% a month between top and bottom tenth, t 7.7),
and stocks that rose overnight last month fall during the day (3.0% a month, t 9.7), before costs.

## Rules

Universe: today's S&P 500 members with Yahoo daily prices, average dollar volume of at least $20 million over 21 days.
Every position opens at the opening price and closes at the closing price of the same day. Nothing overnight.
Equal dollars long and short, one tenth of the stocks on each side, equal weight, chosen with data up to yesterday only.

- M (main): average of the ranks of T1 and T2.
- T1: highest minus lowest sum of open-to-close returns over the last 21 days.
- T2: lowest minus highest sum of close-to-open returns over the last 21 days.
- G: smallest minus largest overnight gap this morning. Diagnosis only: it needs the open to be known, so it cannot
  be traded at the open. It would need its own test with a later entry.

Costs: 1.5 hundredths of a percent (bp) of each order, so 3 bp per position per day. Also shown at 1 and 3 bp.

## Periods and pass mark

1. 2005 to 2014, first look. 2. 2015 to 2021. 3. 2022 to 2026, opened only if M passes 1 and 2.
M passes a period when the result after costs has t of 2 or more and is above zero in at least 60% of years.

Known weakness: today's members are the survivors. Failed companies are missing, which flatters the long side.
So the long and short sides are also shown apart, and a pass earns a paper test, not money.

## Second rule, written after M failed 2015 to 2021 (M's 2022 to 2026 stays closed)

M: passed 2005-2014 (t 3.4 after costs) and failed 2015-2021 (t -2.3). Dropped.
G was only a diagnosis, but the size of the gap could be explored on 2005-2014. The bigger the gap, the bigger the
reversal: gaps of 2 or more normal sizes gave back 33 to 57 bp a trade. Seven size bands were looked at, one is used.

- X (big gap fade): z = (stock's gap minus SPY's gap) / the usual size of that number over the last 63 days.
  z of 2 or more: short at the open. z of -2 or less: buy at the open. Close at the close. No other filter, news included.
- Tradeable at the open because a limit-on-open order fills only if the opening price is beyond the limit.
- Each position is 10% of the account, all positions together at most 200% (shared equally above that).
  The difference between longs and shorts is offset with SPY, bought or sold at the open and closed at the close.
- Costs: 5 bp a position per round trip (opening prices are rougher), 1 bp on the SPY offset. Also shown at 10 bp.

Pass mark on 2015-2021, opened once for X: t of 3 or more after costs and 60% of years up. Only then 2022-2026, once: t of 2 or more.
Two known ways to be fooled, both checked: survivors flatter the buys, so the shorts must also earn on their own;
and Yahoo's opening price may not be a price one could get, so recent trades are repeated with entry at the end of
the first 5 minutes, using 5-minute prices.
