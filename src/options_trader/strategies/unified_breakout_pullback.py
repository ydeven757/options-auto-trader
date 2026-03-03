from __future__ import annotations

import pandas as pd

from options_trader.strategies.directional_spread import DirectionalSpreadStrategy


class UnifiedBreakoutPullbackStrategy(DirectionalSpreadStrategy):
    def __init__(
        self,
        fast: int = 20,
        slow: int = 100,
        regime_fast: int = 50,
        regime_slow: int = 200,
        breakout_lookback: int = 20,
        pullback_ema: int = 21,
        iv: float = 0.20,
        rate: float = 0.04,
    ):
        super().__init__(fast=fast, slow=slow, iv=iv, rate=rate)
        self.regime_fast = regime_fast
        self.regime_slow = regime_slow
        self.breakout_lookback = breakout_lookback
        self.pullback_ema = pullback_ema

    def _regime(self, bars: pd.DataFrame) -> int:
        if len(bars) < self.regime_slow:
            return 0
        close = bars["close"]
        sma_fast = close.rolling(self.regime_fast).mean().iloc[-1]
        sma_slow = close.rolling(self.regime_slow).mean().iloc[-1]
        px = float(close.iloc[-1])
        if px > sma_slow and sma_fast > sma_slow:
            return 1
        if px < sma_slow and sma_fast < sma_slow:
            return -1
        return 0

    def _breakout_signal(self, bars: pd.DataFrame, regime: int) -> int:
        if len(bars) < self.breakout_lookback + 2:
            return 0
        c = bars["close"]
        prev = float(c.iloc[-2])
        hi = float(c.iloc[-(self.breakout_lookback + 1):-1].max())
        lo = float(c.iloc[-(self.breakout_lookback + 1):-1].min())
        if regime > 0 and prev >= hi:
            return 1
        if regime < 0 and prev <= lo:
            return -1
        return 0

    def _pullback_signal(self, bars: pd.DataFrame, regime: int) -> int:
        if len(bars) < self.pullback_ema + 3:
            return 0
        c = bars["close"]
        ema = c.ewm(span=self.pullback_ema, adjust=False).mean()
        c_prev = float(c.iloc[-2])
        c_now = float(c.iloc[-1])
        e_prev = float(ema.iloc[-2])

        # bullish pullback reclaim / bearish rejection
        if regime > 0 and c_prev <= e_prev and c_now > e_prev:
            return 1
        if regime < 0 and c_prev >= e_prev and c_now < e_prev:
            return -1
        return 0

    def _signal(self, bars: pd.DataFrame) -> int:
        regime = self._regime(bars)
        if regime == 0:
            return 0

        b = self._breakout_signal(bars, regime)
        if b != 0:
            return b

        p = self._pullback_signal(bars, regime)
        if p != 0:
            return p

        # fallback to base MA trend only if aligned with regime
        base = super()._signal(bars)
        return base if base == regime else 0
