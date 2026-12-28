# Practice futures book

Runs trend and carry together on made-up money. The rules, and how the result will be
judged, are in [RULES.md](RULES.md). There is no broker connection.

```bash
python -m quant_paper.book STATE_DIR            # mark every finished day since the last run
python -m quant_paper.book STATE_DIR --preview  # show today's signals, save nothing
```

`STATE_DIR` holds `state.json` (positions), `days.csv` (daily result) and `trades.csv`
(practice fills). Missed runs are caught up day by day. Prices come from Yahoo Finance
and are not stored. A day counts as finished once the next day has begun in New York.
