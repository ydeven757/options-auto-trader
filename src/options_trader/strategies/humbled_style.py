from __future__ import annotations

import pandas as pd

from options_trader.strategies.directional_spread import DirectionalSpreadStrategy


class HumbledStyleStrategy(DirectionalSpreadStrategy):
    """Daily proxy for Humbled-Trader-like momentum logic.

    Notes:
    - ORB/VWAP are intraday concepts; this class approximates with daily data.
    - Uses trend regime + breakout + pullback continuation + range expansion.
    """

    def __init__(
        self,
        fast: int = 10,
        slow: int = 30,
        regime_fast: int = 50,
        regime_slow: int = 200,
        breakout_lookback: int = 20,
        pullback_ema: int = 9,
        atr_len: int = 14,
        range_expansion_mult: float = 1.1,
        iv: float = 0.20,
        rate: float = 0.04,
    ):
        super().__init__(fast=fast, slow=slow, iv=iv, rate=rate)
        self.regime_fast = regime_fast
        self.regime_slow = regime_slow
        self.breakout_lookback = breakout_lookback
        self.pullback_ema = pullback_ema
        self.atr_len = atr_len
        self.range_expansion_mult = range_expansion_mult

    def _regime(self, bars: pd.DataFrame) -> int:
        if len(bars) < self.regime_slow:
            return 0
        c = bars["close"]
        s50 = c.rolling(self.regime_fast).mean().iloc[-1]
        s200 = c.rolling(self.regime_slow).mean().iloc[-1]
        px = float(c.iloc[-1])
        if px > s200 and s50 > s200:
            return 1
        if px < s200 and s50 < s200:
            return -1
        return 0

    def _atr(self, bars: pd.DataFrame) -> float:
        if not {"high", "low", "close"}.issubset(set(bars.columns)) or len(bars) < self.atr_len + 2:
            return 0.0
        h = bars["high"]
        l = bars["low"]
        c = bars["close"]
        pc = c.shift(1)
        tr = pd.concat([(h - l).abs(), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
        return float(tr.rolling(self.atr_len).mean().iloc[-2])

    def _range_expansion_ok(self, bars: pd.DataFrame) -> bool:
        if not {"high", "low"}.issubset(set(bars.columns)) or len(bars) < self.atr_len + 2:
            return True
        prev_range = float((bars["high"].iloc[-2] - bars["low"].iloc[-2]))
        atr = self._atr(bars)
        if atr <= 0:
            return True
        return prev_range >= atr * self.range_expansion_mult

    def _breakout(self, bars: pd.DataFrame, regime: int) -> int:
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

    def _pullback_continue(self, bars: pd.DataFrame, regime: int) -> int:
        if len(bars) < self.pullback_ema + 3:
            return 0
        c = bars["close"]
        ema = c.ewm(span=self.pullback_ema, adjust=False).mean()
        c_prev = float(c.iloc[-2])
        c_now = float(c.iloc[-1])
        e_prev = float(ema.iloc[-2])
        if regime > 0 and c_prev <= e_prev and c_now > e_prev:
            return 1
        if regime < 0 and c_prev >= e_prev and c_now < e_prev:
            return -1
        return 0

    def _signal(self, bars: pd.DataFrame) -> int:
        regime = self._regime(bars)
        if regime == 0:
            return 0

        if not self._range_expansion_ok(bars):
            return 0

        b = self._breakout(bars, regime)
        if b:
            return b

        p = self._pullback_continue(bars, regime)
        if p:
            return p

        base = super()._signal(bars)
        return base if base == regime else 0
