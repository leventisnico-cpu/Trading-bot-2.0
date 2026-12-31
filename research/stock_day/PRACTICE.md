# Practice account: big gap fade, version 1, from December 31, 2026

Approved by Nico on December 31, 2026. $100,000 of practice money, apart from the team's SPY trades. Places no orders.

- Choice: rule X in RULES.md, on the names in stocks.txt. In at the 9:35 price, out at the 15:55 price (12:55 on short days).
- At most 5% of the account in one stock and 100% together, plus SPY to offset the difference. 5 bp cost a trade, 1 bp on SPY.
- Worked out after the close from real 5-minute prices. The choice uses only the opening prices, so nothing later can leak in.
- Recorded days are never changed. A rule change starts a new version and a new count.
- Read at 60, 125 and 250 days. It counts as confirmed only at t of 2 or more after costs. A strategy as good as 2022-2026
  would need years to show that, so an early good or bad month decides nothing.
- The number of trades swings a lot: none on quiet days, over 100 on wild ones. Typical is 14 a day since 2022, the average is 24.
- Stops for good if the account falls 10%.
- Known limits: practice fills are assumed at the 5-minute price, so real costs still have to be measured before any money.
