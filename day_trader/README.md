# Day trader

Runs the [day-trader skill](https://github.com/Jakeschincariol/day-trader-skill) by itself on
**practice money**. The skill's own entry timer, exit planner, sizer and risk checker make the
decisions (copied to `.claude/skills/trader-*`, commit `3d0f4ef`, MIT, unchanged).

**The setups failed their test.** See [RULES.md](RULES.md). There is no broker code here.

```
python3 -m day_trader.book STATE_DIR --cache EMPTY_DIR     # trade every finished session not yet seen
python3 -m day_trader.study CACHE_DIR                      # the test in RULES.md
```

It runs after the close, on 5-minute bars, taking each decision with only the bars that existed
at that minute. Fills are simulated, so real ones would be somewhat worse.

| Limit | Value |
|---|---|
| Risk per trade | 0.5% of the account |
| Planned losses per day | 1.5% |
| Trades per day | 3, at most 1 per sector |
| Position | 25% of the account, no borrowing, no shorts |
| Costs | refused if they exceed 20% of the money at risk |
| Down 5% from the peak | risk is halved |
| Down 8% from the peak | the account stops for good |
| Prices missing for over 10% of stocks | no trades that day |
| Trades and equity disagree | nothing runs until a person looks |

Early-close days are skipped. News and earnings are not checked, so a stock can be bought on
its earnings day. The holiday calendar comes from the skill and ends with 2027.

`universe.csv` is the S&P 500 list from github.com/datasets/s-and-p-500-companies.
