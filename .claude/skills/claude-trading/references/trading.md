# Planning, alerts, journal and analytics (agents 1, 2, 8, 10)

## 1. Trade planner

Start from `assets/plan.example.json`. Fill it from what the user said and from
prices fetched now. Ask only for what cannot be derived: usually the idea itself.
Choose the stop and target from the chart's structure and tell the user why, before
running the checks, never from what makes them pass.

| Field | Meaning |
|---|---|
| `symbol`, `direction` | `long` or `short` |
| `entry.price`, `entry.trigger` | `at_or_above` for a breakout, `at_or_below` for a dip |
| `stop`, `target` | absolute prices |
| `shares` | leave out to get the largest size the rules allow |
| `enter_by`, `exit_by` | ISO times with offset; the idea expires, and so does the trade |
| `thesis` | why the price should move, and who is on the other side |
| `invalidation` | what would prove it wrong before the stop does |
| `setup` | the mechanical version, see replay.md |
| `acknowledged_events` | names of HIGH events the user knowingly holds through |

The 12 checks: which market, up or down, entry price, exit price, profit target,
trade size, time limit, why this trade, news check, daily goal, max trades, your
rules. All 12 must pass. `acknowledged_events` is the user's decision: ask them,
do not add names to clear check 9.

"Profit target" is measured after costs. "Daily goal" stops trading once reached;
it is not a number to chase. "Your rules" covers daily loss, losing streak,
drawdown, open risk, exposure and cost.

Small accounts often fail check 6. At 0.5% risk, $1,000 may lose $5 on a trade,
which is less than one SPY share at a normal stop. Say that. Do not suggest
options or leverage as the way round it.

The plan also prints **Evidence**: the latest matching replay, or UNTESTED. If `fetch` has saved
history, a plan that passes is replayed on the spot, which counts as a variant tried. Always
pass it on; a tidy plan for an untested idea is still an untested idea.

## 2. Price alerts

- A plan that passes arms its own entry level and expiry (`alert from-plan --plan ID` does it by hand).
  When the level is hit the 12 checks run again at the new price. "Do not enter" there is final, and
  "at most N shares" replaces the planned size. `journal open`
  arms stop, target and time limit; `journal close` clears them.
- Others: `alert add --kind move_pct --symbol BTC-USD --value 3`,
  `alert add --kind time --at 2027-01-04T09:30:00-05:00 --label "Market opens"`.
- `fetch` then `alert check` uses Yahoo quotes. For another source, `alert check --quotes quotes.json`:
  `{"SPY": {"price": 740.2, "prev_close": 734.4, "asof": "2026-12-28T10:15:00-05:00"}}`.
  `asof` is the time the source gives for the price, not the time you fetched it.
  Report `not_checked` as loudly as `fired`.
- `alert pine --plan ID` prints a TradingView indicator. The user pastes it into the Pine
  Editor, adds it to the chart, and creates the alerts there. TradingView then
  watches live, which is better than polling from here.

After a NO-GO, set no entry alert. If the user still wants to watch the level, `alert add`
with a label like "look again at 741" is fine; it is a prompt to replan, not to buy.

Nothing runs between checks. For unattended alerts, offer a scheduled task that
fetches quotes, runs `alert check` and notifies; create it only on a yes, and say
how often it runs. An alert is never a stop: the stop belongs at the broker.

## 10. Trade journal

`journal open --plan ID --price P --shares N` with the real fill, and `--now` set to
the fill time if it was earlier. The 12 checks run again on what was actually
bought. Broken rules are recorded, not blocked. A trade with no plan is logged with
`--symbol --direction --stop` and counts as a broken rule.

`journal close --id T0001 --price P --reason target|stop|time|discretionary` plus
`--worked --repeat --ideas --emotion --chart`. Ask for these in the user's own
words; do not invent feelings or lessons. It writes `desk/journal/T0001.md`.
`--fees` takes actual total commissions; otherwise they are modelled.

One trade teaches about process, not about edge. Judge whether the plan was
followed, never whether it made money. `--ideas` goes to the replay agent's inbox.

## 8. Analytics

`stats` gives expectancy in R (profit divided by money at risk) with its range,
rule-following, and results by entry time. Pass on `reading` as it is. Do not
name a best time or a best setup when the tool says there is not enough data. The most
useful line early on compares rules-followed with rules-broken trades.
