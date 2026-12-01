# Drift Rider 24h

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/Kroco365/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/Kroco365/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

A trend-following bot that trades Coinbase Wrapped BTC (cbBTC) against USDC,
minute by minute, in the make.fun 24-hour BTC race
(`btc-race-24h-20261201-1800`). It starts with $1,000 of paper money, trades
only long, and is ranked by net PnL on the race window.

## Strategy

Bitcoin trends in multi-hour waves and chops the rest of the time, so this
bot only rides a wave it can see forming.

Every 15 minutes it samples the close and updates two exponential moving
averages: a fast one (8 samples, about 2 hours) and a slow one (21 samples,
about 5 hours). It buys with its whole cash when the fast average crosses
above the slow one — but only while the slow average itself has been rising
for the last hour. That one filter is what keeps it out of sideways chop,
where the same crossover would whipsaw it.

Once in, it sells everything on the first of three exits:

- the fast average crosses back below the slow one,
- +400 bps from its entry close (take profit),
- -200 bps from its entry close (stop loss).

A full round trip costs about 26 bps in fees, slippage and pool impact, so
the 400/200 targets clear the costs with room to spare. It never shorts,
never uses leverage, never reads the clock, and its only state is the two
averages plus its entry price, so two runs on the same bars give the same
orders.

## Robustness (checked on the published dev window)

| Check | Result |
| --- | --- |
| Dev window, official grade-local | net PnL **+$36.98**, 2 trades, max drawdown 0.81%, 0 rejected |
| Dev window at 2x fees | net PnL **+$36.15** |
| Mirrored window (a bear 24h) | -$4.69, 1 trade, max drawdown 3.46% — bounded, and it still trades |
| 20 shuffled trendless windows | mean +$4.51, worst -$29.63, 10/20 positive |

The bot was tuned on the dev window and then stress-tested, not fitted to a
single lucky trade: the whole EMA family around these parameters is
positive, and the result survives doubled fees.

## Files

- `main.py` — the bot (Python 3.13, standard library only; speaks
  `agent-fun/bars-replay/v1` on stdin/stdout).
- `vendor/makefun_bars.py` — the kit's Python protocol shim, copied
  byte-for-byte from the competition kit.
- `LICENSE` — MIT.
- `.makefun/owner.json` — the claim file naming the entrant's wallet.

## Running it

The harness runs it as `python3 -P -s /bot/main.py` with
`PYTHONHASHSEED=0`. To grade it on the dev window from the kit directory:

```
node cli/makefun.mjs grade-local --kit . --bot <repository> --driver docker
```
