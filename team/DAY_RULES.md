# The team day trades SPY and Bitcoin, long and short

Written 2026-12-30, before these rules were run on any price. Nico, the same day: "right now we're not doing buying and
holding. We're doing hedge fund style, proactive daily day trades. Longing positions, shorting positions." Paper trading no
longer waits for a passed test: its job is to find what works. Practice money only, one team, ten agents, two markets.
The hold-for-days strategy in RULES.md ended at the price of 2026-12-30 21:16 UTC. The account carries on with its money.

**Clock.** Decisions at every finished 5-minute bar. Orders fill at the next 1-minute open. Stops are checked on 1-minute prices; if
the price opens beyond a stop, it fills there. Never held overnight: SPY is flat from 15:55 New York (new trades 10:00 to 15:00),
Bitcoin from 23:55 UTC (new trades 00:30 to 23:00).

| Agent | Part (vote: +1 up, -1 down, 0 no view) |
|---|---|
| Scanner | A close beyond the highest or lowest price of the last 12 bars, kept for 6 bars |
| Movers | A 5-minute move over 3 normal ones, votes with it for 6 bars |
| Big money | Price against the day's average traded price (Bitcoin: plain average, Yahoo's coin volume is half zeros), beyond 0.1 of a normal hour |
| Time machine | What came in the next hour at this time of day on the last 20 days, if clear (t beyond 1) |
| Analytics | Price outside the band the day usually stays in at this time (average move from the open, 14 days) |
| Research | The other market's last hour, if over half a normal hour. No view while the other is closed |
| Journal | Gives each voter a say of 0 to 2 from how its votes did over the next hour, last 20 days |
| Calendar | No new trades from 30 minutes before to 60 minutes after a Fed decision, or during a hold in `holds.csv` |
| Planner | Long at a score of +0.6, short at -0.6, with 3 votes or more. Leaves when the score reaches 0 or turns. Size: 0.25% of the account at the stop, at most 60% of it in SPY and 40% in Bitcoin, so never borrowed |
| Alerts | Stop at one normal hour's move from the entry; 30 minutes without a new trade after one. After a 1% loss in a UTC day no new trades that day. Half size at a 4% fall from the peak until back to 2%. All stops at 10% |

The score is the average of the votes that have a view, weighted by the journal. There is no profit target: the fast-test thread found
that capping momentum trades at twice the risk lost on 2020-2023, so winners run until the score or the day ends.

**Costs, each side:** SPY 0.01% of the amount, Bitcoin 0.05%, as in `research/fast`. Bitcoin's is that of a futures contract, because
shorting it needs one; the 0.20% of the old strategy was for buying coins. Cash earns nothing and short funding is not counted.

## When something is replaced

- After every 100 closed trades: if the average trade after costs is below zero, the strategy is replaced by one written down first.
- An agent is fired when the team is reliably better without it: t of -2 or lower on daily differences after 20 days. Checked on Saturdays.
- Rules are not changed because of a bad day.

## What would prove it

At least 300 closed trades on new prices with an average above zero after costs and t of 2 or more, and a fall under 10%. At 5 to 10 trades a
day that takes one to three months. The fast-test thread tests the same rules on older prices alongside. Real money stays Nico's decision.
Replays of past days are for watching and are never counted in the live record.
