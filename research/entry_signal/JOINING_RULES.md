# Shorting a stock on the last day before it joins an index

Written on 2026-12-31, before the check in part 1 was run and before the first recorded trade in part 2.

Buying S&P 500 additions on their last day before joining failed (RESULTS.md, rule R: 253 trades). The opposite
made about +31 bp a trade after 10 bp of costs, but that was only seen afterwards, so it is an idea and not a result.
Possible reason: funds that know the date buy early, and the price sags once everybody has what they need.

## Part 1, one check on stocks not used for this before

- Additions to the Nasdaq 100 from 2008 on (public GitHub repository unliftedq/index-constitution,
  history/nasdaq100.csv), leaving out any that joined the S&P 500 within 5 days of the same date.
- Short at the open of the last trading day before joining, out at the close, SPY bought against it, 10 bp a trade.
- One try, project total about 256. **Mark: t of 2 or more, counted by day.** It is a different index, so passing
  supports the idea and does not replace part 2.

## Part 2, the record on new S&P 500 additions (no orders)

- Every stock S&P Dow Jones Indices announces for the S&P 500 with a joining date after 2027-01-04, if the
  announcement came out before that last day's open. Source: its press releases (press.spglobal.com).
- Left out: stocks with fewer than 20 trading days before (new spin-offs, such as Axiom Solutions on 2027-01-04).
  A stock that is left out is still listed, with the reason.
- Short on the last trading day before joining, out at 15:55 (12:55 on short days), SPY against it. Two entries are
  recorded: the opening price (an auction order can get it, because the decision does not need it) and 9:35. The 9:35
  entry decides. 10 bp a trade.
- Recorded lines are never changed. No size, time or filter is changed.
- **It counts as confirmed at 50 trades or more with t of 2 or more at 9:35, counted by day.** If the average at
  50 trades is zero or less, it is dropped.
- Expected pace: 15 to 20 trades a year. One trade swings about 280 bp, so if the true gain is 31 bp, even 50
  trades will probably not be enough to prove it. This is a slow record, not a way to a signal soon.
- After confirming it goes through the Monte Carlo, and only then to the team.

## Result of part 1 (run once, after commit fae5f4a)

151 of 191 Nasdaq 100 additions had prices, 79 days: the short **lost 76 bp a trade** after costs, won 38%, t -1.88.
**Failed, and in the wrong direction:** there the joining stocks rose on that day. The gain seen on S&P 500 additions was
therefore probably luck. Part 2 still records new S&P 500 additions as written, with low expectations.
