# BTC 24h race bot — dip-buy, take profit, stop

[![make.fun](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/kansudo/btc-race-24h-20261130-0200/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/kansudo/btc-race-24h-20261130-0200/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)

[Bounty page](https://make.fun/bounty/btc-race-24h-20261130-0200)

A bot that trades cbBTC/USDC on 1-minute bars with $1,000 of paper money
for the 24-hour race. It does one thing: it buys a real dip and takes a
real profit.

## How it works

Measured first on the frozen 24h dev window: the market is mostly flat
noise (mean 1-minute move 3 bps, a quarter of bars flat) with occasional
multi-hour dips that recover. A full-size round trip costs about 44 bps
in fees, slippage and pool impact at this window's depth, so fast signals
lose to fees — EMA cross and Bollinger both finished deep in the red on
the dev window, and buy-and-hold lost $2.77.

- **Dip leg:** while flat, if the latest close is at least 175 bps below
  the trailing 240-bar high, buy with all cash. At most 3 dip entries
  per run, and none after bar 1320 — a position opened that late cannot
  exit properly before the forced flatten.
- **Exit:** sell everything at +350 bps above the entry price, or
  −150 bps below it. **Trailing floor:** once a dip leg is +200 bps in
  profit, a +100 bps floor arms — if the rally fades back to the floor
  before the take-profit, the bot banks the gain instead of riding it
  down to the stop.
- **Fallback leg:** if nothing has traded by bar 1200, buy anyway so the
  entry still meets the race's 1-trade guardrail on a window with no dip.
  Take profit +200 bps, stop −150 bps, hard exit at bar 1380.

Everything is integer arithmetic, no floats, no clock, no randomness, so
two runs on the same data produce byte-identical action logs.

## Results on the dev window (official grade-local)

- Net PnL **+$36.70**, 2 fills, max drawdown **0.84%** — the dev gate
  needs only above $0.
- The same rule shape made +$20.42 on the sibling 4-hour race's window,
  and every neighbour in the parameter plateau (drop 150–200 bps,
  take-profit 280–350 bps) is positive on both windows.
- Stress tests: ±3% drift added to the dev window gives −$10.83 to
  +$37.71 with max drawdown 3.19%; shuffled-return flat windows give
  −$16.90 to +$13.40 with max drawdown 1.85%. Nothing tested comes
  close to the 25% drawdown limit.

## Files

- `main.py` — the bot (Python 3.13, standard library only)
- `vendor/makefun_bars.py` — the kit's Python SDK shim, byte for byte
