# Paper trading loop

Takes a strategy's signal through the desk's 12 checks, sizes it, places a
simulated order with its stop and target attached, manages it, and writes the
result to the journal. **Simulated money only.**

```
python -m paper_loop demo                       # one synthetic day, signal to exit
python -m paper_loop run --bars SPY=spy_5m.csv --calendar calendar.json
python -m paper_loop status
python -m paper_loop kill --reason "..."        # cancels orders, closes trades on the next bar
python -m paper_loop reset --by Nico
```

Needs Python 3.11+ and no packages. Files go to `./paper_desk` (git-ignored) unless
`--home` says otherwise: `rules.toml` (limits, starting at $25,000), `events.jsonl`
(every signal, refusal, order and fill), `trades.jsonl`, and `journal/T0001.md`.
[examples/demo_run.txt](examples/demo_run.txt) is the demo's output.

## The strategy is a placeholder

`PLACEHOLDER-not-TJR` exists to exercise the loop. It is not TJR's rules, it has
not been tested, and its results mean nothing. To plug in a real rule set, subclass
`Strategy` in [strategy.py](strategy.py): one method that reads completed bars and
returns a `Signal` or `None`, plus a `name` and an `evidence` line saying what the
backtest concluded. Then set `strategy = "package.module:ClassName"` in a copy of
[config.toml](config.toml) and pass it with `--config`.

## What happens on each bar

1. If the kill switch is on: cancel everything, close everything, stop.
2. Record fills. If the journal and the broker disagree, trip the kill switch.
3. Check the day's loss and the drawdown, **open losses included**.
4. Close trades at their time limit; move the stop to breakeven if configured.
5. Re-run the 12 checks on waiting entries; cancel any that would now fail.
6. Ask the strategy. A signal must pass all 12 checks at its entry price *and* at
   the worst fill the order allows.

| Limit | Set in | When it is hit |
|---|---|---|
| Risk per trade, open risk, position size, trades per day | `rules.toml` | the trade is refused |
| Daily loss | `rules.toml` | flat, and no more trades that day, even after a restart |
| Drawdown | `rules.toml` | kill switch: off only by `reset` with a name |
| Broken strategy, out-of-order bars, any unexpected error | always on | kill switch |
| Missing bars, or a day that starts after 09:30 | always on | no new trades in that symbol that day |
| No news calendar | always on | every trade is refused |

## Why it cannot trade real money

`SimBroker` is the only broker, and the loop checks for that exact type. The package
imports nothing that can reach a network (a test enforces it), holds no credentials,
and `mode` accepts one value. A strategy module is ordinary Python, though, so read
one before running it.

A paper account at a broker would be a new `Broker` subclass added to
`ALLOWED_BROKERS`, in its own reviewed change. The interface is
`submit / cancel / move_stop / close / working / positions / advance`.

## Assumptions to confirm

- SPY, QQQ and IWM shares, not futures. Long only: `allow_short` is off in the rules.
- Five-minute bars stamped with their open time. Entries 09:35 to 11:30 New York,
  flat by 15:55, nothing overnight.
- Costs are the desk's defaults ($1 minimum per order, 1 bp spread, 2 bps slippage
  a side), not a broker's schedule.
- With those costs the rules refuse any stop closer than about 0.3% of price, because
  costs would pass 20% of the money at risk. Tight intraday stops mostly fail this.
- No borrowing. Pattern-day-trading and settlement rules are not modelled.

## Known limits

- A trade still open when the file ends is closed at the last price, with the reason `data_end`.
- It replays a file of bars. There is no live price feed yet.
- Bars hide the order of prices inside them, so fills are pessimistic: stop before
  target, and no target on the entry bar.
- The simulator's positions are not saved. If a run dies mid-trade, the journal keeps
  an open trade and the next run refuses to start until it is closed by hand with
  the desk's `journal close`.
