# The team day trades the S&P 500 (SPY), long and short

**In force: version 3, from the open of 2026-12-31: version 2 below, but no trades on quiet days (PLAYBOOK.md).** Version 2 never traded. Practice money only, one team, the S&P 500 only (through SPY), nothing overnight.
Nico, 2026-12-30: "just focus on the S&P 500 and just trade that ... copy profitable traders that publicize their strategies".

The rule is the half-hourly breakaway of Zarattini, Aziz and Barbon ("Beat the Market"), chosen by the fast-test thread
(`research/fast/COPY_RULES.md`, PR 20, commit 5cfcbf0) as the best of eight published rules. It uses 5-minute bars and New York time.

- Usual move at a time of day: the average of |close / that day's open - 1| at that time over the last 14 sessions that had it.
- Upper line: the higher of today's open and yesterday's close, times (1 + usual move). Lower line: the lower of the two, times (1 - usual move).
- Looks at 10:00, 10:30 ... 15:30 only. Close above the upper line and the day's average traded price: long. Below the lower line and
  that average: short. Otherwise no position. That is entry, exit and reversal. Filled at the next 1-minute price.
- Closed at 15:55, or 12:55 when the market closes at 13:00.
- Size: 0.25% of the account divided by one normal day (standard deviation of the last 14 daily moves), at most 50% of the account.
- Cost: 1 cent a share each side, as in the test. Real fills on TradingView are logged, because at 2 cents most of the profit is gone.

| Agent | Part in version 2 |
|---|---|
| Analytics | Finds the usual band. Decides |
| Big money | The day's average traded price. Must agree |
| Planner | The looks, the size, the end of the day |
| Alerts | Emergency stop 3 normal days from the entry, half an hour without a new trade after one; no new trade after a 1% loss in a day; half size at a 4% fall until 2%; all stops at 6% |
| Calendar | News holds from `news.py`: they only prevent new trades |
| Journal | Records every trade and the running result |
| Scanner, movers, time machine, research | Say what they see at every look. They do not vote, because the test was done without them |

Not in the test: the emergency stop, the limits of the alerts agent, the news holds, and nothing else: the first test skipped afternoons for 14 sessions
after a 13:00 close, and was rerun. On October to December 2026 both codes give the same trades otherwise.

**Tested** (rerun with the 13:00 closes handled as here, commit e11c249): 2005 to 2023, 4,221 trades, 36% won, +2.4 basis points a trade after costs,
t 3.15, about +1.3% a year at this size, largest fall 5.0%, up in 14 of 19 years. It missed the test's pass mark (2.4) in both periods (2.20 and 1.86).
Looked at after about 102 tries, where luck alone can reach t 3.3, so **not proven**. Others report it weak since 2024. 100 trades in a row
were up 60% of the time, and telling edge from luck on live trades alone would take about 3,000.

**Final check, opened once, 2024-01 to 2026-09: FAILED.** Version 3 as it stands: 553 trades, -4.7% a year at the paper's full size (t -0.63): 2024 +17.8%,
2025 -18.8%, 2026 -11.6%. At the team's size, about an eighth, that is about -0.6% a year. Version 2, with quiet days, was flat (+0.4%, t 0.04), so leaving them
out did not help on unseen prices. The other finalists gave nothing either. Version 3 keeps trading on paper unchanged, because these results support no switch, and
only as practice. SPY 5-minute prices from 2005 to 2026 are now all used for choosing rules: only new days can prove anything.

**Idea on trial, recorded but never traded** (`ideas/afternoon-short.csv` in the team folder, from the open of 2026-12-31): if SPY at 14:00 is down at least one normal
day's move from yesterday's close, short at the next price, out at 15:55. It was picked out of 36 afterwards (+5.4% a year in 2024 to 2026, 78 trades, but it failed
2020 to 2023), so its past proves nothing. It is outside version 3's account and count.

## When something is replaced, and what would prove it

`boss/RULES.md` decides, on live practice trades only: results are judged at 100, 200, 300 and 400 closed trades of one version of these
rules, and there a version passes, carries on or is dropped. This is version 3. The number goes up when anything that decides entries, exits or
size changes, a replaced agent included, and the count starts again. Nothing is changed because of a bad day.

The fast-test thread tests the same rules on older prices alongside. Replays of past days are for watching and are never counted in the live
record. The hourly run works trades out from the prices after the fact, so a trade counts as really placed only when it reached
TradingView in time (`on_tradingview`). Real money stays Nico's decision.

## Version 1, ended 2026-12-30 (two Bitcoin trades, no SPY trade)

Written 2026-12-30, before it was run on any price.

**S&P 500 only since 2026-12-30, 21:34 UTC**, on Nico's order ("just focus on the S&P 500 and just trade that"), through SPY. Bitcoin trades
stopped; the research agent still reads its price. Version 1 failed its test on 2018 to 2023 (`research/fast`, PR 20: SPY 3,747 trades, -0.10R after
costs, every year lost; Bitcoin worse), so version 2 will be the best published S&P 500 day-trading rule from that thread, with its honest numbers.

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
| Alerts | Stop at one normal hour's move from the entry; 30 minutes without a new trade after one. After a 1% loss in a UTC day no new trades that day. Half size at a 4% fall from the peak until back to 2%. All stops at 6% (a funded account may close at 8%; set before the first trade) |

The score is the average of the votes that have a view, weighted by the journal. There is no profit target: the fast-test thread found
that capping momentum trades at twice the risk lost on 2020-2023, so winners run until the score or the day ends.

**Costs, each side:** SPY 0.01% of the amount, Bitcoin 0.05%, as in `research/fast`. Bitcoin's is that of a futures contract, because
shorting it needs one; the 0.20% of the old strategy was for buying coins. Cash earns nothing and short funding is not counted.

## Replay of version 1, 2026-12-30, after the rules were committed (54380d2)

Oct 6 to Dec 30, 2026 for SPY, Nov 6 to Dec 30 for Bitcoin, decided and filled on 5-minute prices, $100,000:

| Alone | Trades | Won | Average after costs | Before costs | After costs | Largest fall |
|---|---|---|---|---|---|---|
| SPY | 117 | 37% | +0.14R (t +1.4) | +$4,550 | +$3,285 | 0.9% |
| Bitcoin | 339 | 27% | -0.07R (t -0.7) | +$3,608 | -$3,708 | 6.4% |
| Both, from Nov 6 | 419 | 28% | -0.04R (t -0.5) | +$4,783 | -$3,031 | 6.1% |

Not proven. Neither market is reliably different from zero, and Bitcoin's costs eat more than it makes. Nothing was changed because of this.
These dates are now used and may not be used to choose rules.
