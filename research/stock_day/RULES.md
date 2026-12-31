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
