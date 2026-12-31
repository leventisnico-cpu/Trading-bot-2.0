# Day trading many large stocks: results

## M (stocks that keep moving during the day): failed, dropped
2005-2014 +5.5 bp a day after costs (t 3.4). 2015-2021 -3.9 bp (t -2.3). 2022-2026 never opened for it.

## X (big gap fade): passed the second period, missed the final mark

After 5 bp a trade, full size (up to twice the account), about 22 trades a day:

| Period | bp a day | t | Years up | Largest fall |
|---|---|---|---|---|
| 2005-2014 (explored here) | +37.8 | 15.1 | 10 of 10 | 24.6% |
| 2015-2021 (opened once, needed t 3) | +9.2 | 3.73 | 6 of 7 | 18.4% |
| 2022-2026 (opened once, needed t 2) | +5.3 | **1.38, missed** | 4 of 5 | 34.7% |

- Shorts, which survivors cannot flatter, earned +12.5 bp (t 4.8) and +9.9 bp (t 2.8) each before costs.
- The gain is about 10 bp a trade before costs since 2015. At 10 bp of cost nothing is left (t 0.93, then -0.35).
- It has shrunk a lot since 2014. The years 2005-2014 say little about today.

| Size, 2022-2026 | A year | Largest fall | Worst day |
|---|---|---|---|
| Up to 2 times the account | +11.7% | 34.7% | -5.3% |
| Up to 1 times | +6.3% | 19.0% | -2.6% |
| Up to 0.4 times | +2.6% | 8.0% | -1.1% |

## Is the opening price real? Entry at 9:35 instead
October 6 to December 30, 2026, 5-minute prices, 2,195 trades: +27.7 bp a trade from the open and +24.1 bp from 9:35,
before costs. In these 57 days most of the profit survived the later entry. These months were better than usual.
On $100,000 at up to 1 times the account, entry 9:35, exit 15:55, 5 bp a trade: +$5,957 in 57 trading days, 60% won,
58% of days up, best day +$2,520, worst -$1,333, largest fall 2.8%, t 1.2. December lost $354.
These months lie inside 2022-2026, so they are not extra proof.

Weak points: failed companies are missing from the price list, which flatters the buys. Real opening costs are not measured.
Next: practice money on new days, rule unchanged. No tuning on these prices.

## Warning added December 31, 2026: the tables above cannot be traded as shown
They enter at the opening price that also makes the decision. A separate test (PR 23, `learned-round.md`, part 3),
February 2024 to December 2026, 5 bp a trade: decided at 9:29 and filled at the open, t -0.46; entered at 10:30,
t -0.41; decided from the opening price itself, t 1.56. The 9:35 entry can be traded, but it was only checked on the
57 days above. Judge the rule on the practice record (`PRACTICE.md`), not on the older tables.
