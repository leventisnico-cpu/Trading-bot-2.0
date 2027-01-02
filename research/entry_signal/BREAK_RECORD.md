# Practice record of the failed-break trade (V1)

Written on 2027-01-02, before the first recorded day. **Runs from Monday 2027-01-04** (Nico, 2027-01-02: "do what you got to do"), part of the one team. Practice money, no orders, never counted for going live,
never added to another account.

- Rule: V1 of FAILED_BREAK_RULES.md. The model is frozen in `break_model.json`, learned on SPY 2005 to 2026-04-09. It is never trained again in this version.
- `python3 -W ignore -m research.entry_signal.break_record FOLDER`, once a day after the close. Yahoo's 5-minute prices, before the open included.
- In at the price right after the 5-minute bar that breaks the level (9:35 to 10:45), against the break, out at 11:00. At most one trade a day.
- $190,000 a position on a $100,000 account, 1 cent a share a side. The account ends at a 6% fall from its best.
- "Strongest tenth" is measured against the last 250 forecasts in `forecasts.csv`, which starts with the last 250 of the learning prices.
- Recorded days are never changed. Missed days are caught up as long as Yahoo still has them (60 days).
- Read at 60, 125 and 250 trades. Dropped if the average after costs is zero or less at 125. At 58 trades a year this takes years to prove, so an
  early good or bad run means little.
