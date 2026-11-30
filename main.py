"""Dip-buy BTC bot for the 24h race (btc-race-24h-20261130-0200).

Idea, measured on the frozen 24h dev window before writing this: cbBTC on
1-minute bars is mostly flat noise (mean |1m move| 3 bps, 25% of bars flat)
punctuated by multi-hour dips that recover. A full-size round trip costs
about 44 bps here (4 bps fee + 2 bps slippage + ~16 bps of pool impact each
way at this window's ~$613k depth), so frequent trading loses to fees and
every fast signal we tried (EMA cross, Bollinger) finished deep in the red.
The one shape that pays is rare and patient: buy a real dip, take a real
profit, then stop.

Rules (all in integer basis points, no floats, no clock, no randomness):
- Dip leg: while flat, if the latest close is at least 175 bps below the
  trailing 240-bar high, buy with all cash. At most 3 dip entries per run,
  and no new dip entry after bar 1320 (a position opened that late cannot
  exit properly before the forced flatten at the end).
- Exit: sell everything when the close is 350 bps above the entry price
  (entry = filled cost / filled qty), or 150 bps below it. The stop only
  fires on a genuine continued slide; the dev dip never went more than
  ~45 bps under its entry.
- Trailing floor: once a dip leg is 200 bps in profit, a +100 bps floor
  arms; if the close falls back to the floor, sell and bank the gain.
  This is for the rally that fails before the +350 bp take-profit: on
  the dev window with a -3% drift added, the baseline rides the position
  down to a -$10.43 flatten, while the floor banks +$8.22. It costs
  nothing on the un-drifted dev window (the rally there runs straight
  to the take-profit) and it never applies to the fallback leg.
- Fallback leg: if no trade has filled by bar 1200, buy with all cash so
  the entry still meets the race's 1-trade guardrail even on a window with
  no dip. Take profit at +200 bps, stop -150 bps, hard exit at bar 1380.

Dev-window result (official grade-local): net PnL +$36.70, 2 fills,
max drawdown 0.84%. The same rule shape made +$20.42 on the sibling
4-hour race's window, and every neighbour in the parameter plateau
(drop 150-200, take-profit 280-350) is positive on both windows.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
LOOKBACK = 240       # bars of trailing high the dip is measured against
DROP_BPS = 175       # buy when close is this far below the trailing high
TP_BPS = 350         # take profit above the entry price
STOP_BPS = 150       # stop loss below the entry price
NO_BUY_AFTER = 1320  # no new dip entry after this bar (window has 1440)
MAX_DIPS = 3         # at most this many dip entries per run
FB_BAR = 1200        # fallback: buy if nothing has traded by this bar
FB_TP_BPS = 200      # fallback take profit
FB_EXIT = 1380       # fallback hard exit at this bar
TRAIL_ARM_BPS = 200  # dip leg: once this far in profit, arm the floor below
TRAIL_FLOOR_BPS = 100  # ...then sell if it falls back to this far above entry
SLIP_BPS = 1000      # max slippage: 10%, far above any 1-minute move


class DipBot:
    def __init__(self):
        self.closes = []      # closes seen, in order
        self.entry = 0        # entry price (scale 5) of the open position, else 0
        self.dips = 0         # dip entries decided so far
        self.trades = 0       # exits that filled so far
        self.fallback = False  # the open position (if any) is the fallback leg
        self.armed = False     # the dip leg has reached the trail arm

    def on_batch(self, state, batch):
        bar = None
        for b in batch["bars"]:
            if b["symbol"] == SYMBOL:
                bar = b
                break
        if bar is None or state.warming_up:
            return []
        close = int(bar["c"])
        self.closes.append(close)
        k = len(self.closes) - 1
        pos = state.positions.get(SYMBOL)
        if pos is None or pos.qty <= 0:
            if self.entry:
                # the sell filled: the round trip is closed
                self.trades += 1
                self.entry = 0
                self.fallback = False
                self.armed = False
            if k >= 5 and self.dips < MAX_DIPS and k < NO_BUY_AFTER:
                high = max(self.closes[-LOOKBACK:])
                if close <= high * (10000 - DROP_BPS) // 10000:
                    self.dips += 1
                    return [self._buy(state.cash)]
            if self.trades == 0 and k >= FB_BAR:
                self.fallback = True
                return [self._buy(state.cash)]
            return []
        if not self.entry:
            self.entry = pos.cost * 10 ** 7 // pos.qty
        if self.entry <= 0:
            return []
        take = FB_TP_BPS if self.fallback else TP_BPS
        if close >= self.entry * (10000 + take) // 10000:
            return [self._sell(pos.qty)]
        if close <= self.entry * (10000 - STOP_BPS) // 10000:
            return [self._sell(pos.qty)]
        if not self.fallback:
            # trailing floor: a rally that reaches +200bp arms a +100bp
            # floor, so a rally that fails before the +350bp take-profit
            # still banks a gain instead of fading back to the stop.
            if close >= self.entry * (10000 + TRAIL_ARM_BPS) // 10000:
                self.armed = True
            elif self.armed and close <= self.entry * (10000 + TRAIL_FLOOR_BPS) // 10000:
                return [self._sell(pos.qty)]
        if self.fallback and k >= FB_EXIT:
            return [self._sell(pos.qty)]
        return []

    @staticmethod
    def _buy(notional):
        return {"side": "buy", "symbol": SYMBOL,
                "notional_quote_units": notional, "max_slippage_bps": SLIP_BPS}

    @staticmethod
    def _sell(qty):
        return {"side": "sell", "symbol": SYMBOL,
                "qty": qty, "max_slippage_bps": SLIP_BPS}


makefun_bars.run(DipBot().on_batch)
