# Tools from Carm1ne6/quant-strategies, for the ten-agent team

Nico, 2027-01-01: the 34 tools "we must use it". This puts the ones that work for SPY in the hands of the existing ten agents. It is not a separate bot.

`sh team_tools/run.sh /mnt/project-files/` takes one exact, read commit of the repository, runs its bots and writes `team/tools/brief.json`,
`briefs/DAY.txt` and `leans.csv`. About a minute, a few more on a fresh machine. One broken source never stops the others.

**They inform. None adds, blocks or resizes a trade**, because the team's rules were tested without them. Four of them lean up or down by
a rule written before the first record (the `lean_` functions in `brief.py`). Each lean is saved before 9:30 and never changed, and is scored on SPY from 10:00 to 11:00.
At 100 settled leans a tool can be judged; a better entry still has to pass the Monte Carlo step first. Changing a lean rule starts its count again.

| Agent | Tool | Changed from the repository |
|---|---|---|
| Research | macro-regime | Loads the Fed's data with the repository's other loader |
| Time machine | vix-term-structure | Yahoo's closes, because Cboe refuses scripts |
| Big money | cftc-hedge-fund-positioning, options-positioning | |
| Big money | sec-13f-tracker, insider-buys | Off until `SEC_USER_AGENT` holds a contact address; the SEC refuses requests without one. Never write the address in a file here |
| Movers | short-volume | |
| Calendar | earnings-calendar-drift | |
| Scanner | factor-monitor | |
| Alerts | goldman-risk-report | The desk is only a text, so `risk()` is ours, on Goldman's gs-quant |

What was tried and left out, with numbers: `/mnt/project-files/quant-research/quant-strategies-repo/RESULTS.md`.
