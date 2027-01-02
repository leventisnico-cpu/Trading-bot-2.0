# Kraken trend bot

Holds Bitcoin and Ether while they trend up and cash otherwise. It looks once a day, never borrows and never
bets on falls. It holds less when prices swing more.

**Past result after Kraken's fees:** +4.5% a year in 2018-2023, +0.6% a year in 2024-2026, and a loss in both 2025
and 2026. The full comparison, including why grid bots and dip buying were rejected, is in
[`research/kraken/RULES.md`](../research/kraken/RULES.md).

## Practice

    python3 kraken_bot/bot.py practice FOLDER

Needs no key and no packages. It uses Kraken's live prices and 10,000 CAD of practice money, filled at the
worse price and Kraken's highest fee (0.80%). Run it once a day, after midnight UTC.

## Real money

1. On Kraken, open **Settings, API** and create a key with exactly these permissions: Query Funds, Query Open
   Orders & Trades, Query Closed Orders & Trades, Create & Modify Orders, Cancel/Close Orders. **Not** Withdraw.
   The bot refuses a key that can withdraw.
2. Put it in the environment variables `KRAKEN_API_KEY` and `KRAKEN_API_SECRET` where the bot runs. Never put it in
   this repository, which is public, or in a chat.
3. `python3 kraken_bot/bot.py check` tests the key. It places no order.
4. `python3 kraken_bot/bot.py start-live FOLDER 500` lets the bot use 500 CAD and nothing else in the account.
5. `python3 kraken_bot/bot.py live FOLDER` once a day.

## What protects the money

- It spends only what it was given and sells only coins it bought, even if the account holds more.
- A 10% fall from the peak, seen at a daily run, sells its coins and stops it until a person restarts it. A crash
  between two runs can cost more than 10%.
- Each order is written down before it is sent. After a crash or a lost reply it is looked up on Kraken, not resent.
- Late, missing or impossible prices stop the run before any order.
- An order waits five minutes at the lower fee, then takes the price on offer, at most 0.5% away.

To restart after a stop, look at why it stopped, then move `live.json` and `live.csv` aside and use `start-live` again.
To change the currency, edit `QUOTE` in `bot.py`; the account must hold that currency.

Orders against the real exchange are untested until step 3 and the first live run.
