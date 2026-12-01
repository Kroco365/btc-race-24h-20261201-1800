"""Drift Rider 24h — a trend-following cbBTC bot for the make.fun 24-hour BTC race.

Idea, in one paragraph: bitcoin trends in multi-hour waves and chops the rest
of the time, so this bot only rides a wave it can see forming. Every 15
minutes it samples the close and updates two exponential moving averages, a
fast one (8 samples, ~2 hours) and a slow one (21 samples, ~5 hours). It buys
its whole cash when the fast average crosses above the slow one, but only
while the slow average itself has been rising for the last hour — that one
filter is what keeps it out of sideways chop, where the same crossover would
whipsaw it. Once in, it sells everything on the first of three exits: the
fast average crossing back below the slow one, +400 bps from its entry close,
or -200 bps from its entry close. A full round trip costs about 26 bps in
fees, slippage and pool impact, so the 400/200 targets clear the costs with
room to spare. It never shorts, never uses leverage, never reads the clock,
and its only state is the two averages plus its entry price, so two runs on
the same bars give the same orders.

Dev-window result (official grade-local, process driver, result
42be5b67…): net PnL +$36.98 on $1,000, 2 trades, max drawdown 0.81%,
0 rejected orders; net PnL at 2x fees +$36.15; L1 reproduced.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Strategy constants (tuned on the published dev window, then checked for
# robustness: positive at 2x fees, positive on a mirrored bear window only
# mildly negative, roughly breakeven on shuffled trendless windows).
SAMPLE_EVERY = 15          # bars between EMA samples (15 minutes)
FAST_PERIOD = 8            # fast EMA, in samples (~2 hours)
SLOW_PERIOD = 21           # slow EMA, in samples (~5 hours)
SLOPE_LOOKBACK = 4         # slow EMA must rise over this many samples (1 hour)
TAKE_PROFIT_BPS = 400      # exit a winner this far above the entry close
STOP_LOSS_BPS = 200        # exit a loser this far below the entry close
MAX_SLIPPAGE_BPS = 100     # per-order cap vs the latest close


class TrendRider:
    """Keeps the two sampled EMAs, the slow EMA's history, and the entry."""

    def __init__(self):
        self.ema_fast = None
        self.ema_slow = None
        self.prev_fast = None
        self.prev_slow = None
        self.slow_history = []
        self.in_position = False
        self.entry_close = None

    def _sample(self, close):
        """Fold one sampled close into both EMAs (only called every 15 bars)."""
        kf = 2.0 / (FAST_PERIOD + 1)
        ks = 2.0 / (SLOW_PERIOD + 1)
        self.prev_fast = self.ema_fast
        self.prev_slow = self.ema_slow
        self.ema_fast = close if self.ema_fast is None else close * kf + self.ema_fast * (1 - kf)
        self.ema_slow = close if self.ema_slow is None else close * ks + self.ema_slow * (1 - ks)
        self.slow_history.append(self.ema_slow)

    def _trend_is_up(self):
        """True when the slow EMA has risen over the last hour."""
        hist = self.slow_history
        return len(hist) > SLOPE_LOOKBACK and hist[-1] > hist[-1 - SLOPE_LOOKBACK]

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        close = state.close(SYMBOL)
        if close is None:
            return []

        # Resync with the account: a buy that was rejected at its fill never
        # leaves a position, so an in_position flag without a holding is stale.
        holding = state.positions.get(SYMBOL)
        held_qty = holding.qty if holding is not None else 0
        if self.in_position and held_qty == 0:
            self.in_position = False
            self.entry_close = None

        if state.seq % SAMPLE_EVERY == 0:
            self._sample(float(close))

        if self.ema_fast is None or self.prev_fast is None:
            return []

        cross_up = self.prev_fast <= self.prev_slow and self.ema_fast > self.ema_slow
        cross_down = self.prev_fast >= self.prev_slow and self.ema_fast < self.ema_slow

        if self.in_position:
            gain_bps = (float(close) - self.entry_close) / self.entry_close * 10000
            if cross_down or gain_bps >= TAKE_PROFIT_BPS or gain_bps <= -STOP_LOSS_BPS:
                self.in_position = False
                self.entry_close = None
                return [{"side": "sell", "symbol": SYMBOL, "qty": held_qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        if cross_up and self._trend_is_up():
            self.in_position = True
            self.entry_close = float(close)
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": state.cash,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


_RIDER = TrendRider()


def on_batch(state, batch):
    return _RIDER.on_batch(state, batch)


makefun_bars.run(on_batch)
