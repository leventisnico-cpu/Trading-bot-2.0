---
name: claude-trading
description: A ten-agent trading desk for ETF trades (SPY, QQQ, IWM or any watchlist), covering trade plans with 12 pass/fail checks, price alerts and TradingView levels, replaying a setup on past market days, the week's economic calendar, why the market moved, morning research notes, pre-market scans, trading analytics, big-money tracking (13F, insiders, Congress, options, dark pools) and a trade journal. Use it whenever the user has a trade idea, asks "should I buy SPY", wants to size a position, set a stop, target or alert, backtest a setup, prep for the open or the week, asks what moved the market or what hedge funds or Congress are buying, or wants to log or review trades, even if they never say "trading desk".
---

# Claude trading desk

Ten agents share one rules file and one journal. Scripts do the arithmetic and
hold the limits; you do the research, the judgement and the explaining.

```
D="python3 <this skill's folder>/scripts/desk.py"     # Python 3.11+, no packages; on Windows: pip install tzdata
$D init --equity 25000                                # once, with the size the user gives; limits are in desk/rules.toml
$D <command> --help
```

State lives in `./desk` (or `$TRADING_DESK_HOME`, or `--home`). It holds the user's
account size and trades, so `init` git-ignores it. In a cloud session it disappears
with the container: say so, and offer to copy it somewhere durable.

## Which agent

| # | The user wants | Do | Read first |
|---|---|---|---|
| 1 | A trade idea turned into a plan | `plan FILE` | [trading.md](references/trading.md) |
| 2 | Alerts instead of chart-watching | `alert from-plan / add / check / pine` | trading.md |
| 3 | "Would this have worked?" | `replay --bars CSV ...` | [replay.md](references/replay.md) |
| 4 | The week ahead | `calendar set FILE`, `calendar week` | [research.md](references/research.md) |
| 5 | Why the market moved | `movers --bars CSV`, then research causes | research.md |
| 6 | A morning note | `brief`, then research | research.md |
| 7 | What is moving pre-market | `scan --quotes FILE` | research.md |
| 8 | What is working | `stats` | trading.md |
| 9 | What big money is doing | `flow FILE` | research.md |
| 10 | A trade logged or reviewed | `journal open / close / list` | trading.md |

Run only what was asked for. A trade idea needs 4 (calendar) before 1, and 3
before anyone trusts it. The full loop is:
morning 6 → 7 → 4, idea 3 (explicit numbers) → 1 → 2, fill 10, evening 10 → 8, weekend 4 → 5 → 9.

## What must stay true

- **The desk never places orders.** The best verdict is PAPER-GO. Do not route
  around it with a broker tool that happens to be connected. If the user asks
  for a paper order, preview it and get a yes for that order. Real-money orders are
  the user's own to place.
- **NO-GO is final for that plan.** Report which checks failed. Never nudge the
  stop, target, equity or rules to turn it green; that is the failure the desk
  exists to prevent. A different idea is a new plan.
- **Rules change only when the user asks**, and not while a trade is open or on
  a losing day without saying that is what is happening.
- **Unknown is not fine.** Missing calendar, stale quote, no history: say which,
  and do not fill the gap from memory. Prices, dates and events always come from
  a source fetched now, with its link and time. For a connector that
  gives no link, name the connector; never make up a URL.
- **PASSED means "not yet disproved".** Passing leads to paper trading, not to
  real money. Most ideas come back NOT PROVEN. That is the tool working, so
  report it plainly and do not hunt for a variant that passes.
- **No promises of income.** If the user cites a result such as "$42 to $14,880
  in a year", say what it would need: that is about 354 times the money, or
  roughly 63% every month for 12 months. Screenshots are not track records.

## Answering

Lead with the verdict and the one number behind it, then the failed checks or
the plan, then what is unverified. Keep it to what the user can act on. When the
desk says no, cash is a position: say "no trade" without apology.
