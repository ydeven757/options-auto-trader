from __future__ import annotations

from options_trader.strategies.directional_spread import DirectionalSpreadStrategy
from options_trader.strategies.unified_breakout_pullback import UnifiedBreakoutPullbackStrategy
from options_trader.strategies.humbled_style import HumbledStyleStrategy


def build_strategy(name: str, params: dict):
    n = (name or "directional_spread").lower()
    p = params.get(n, {})

    if n == "directional_spread":
        return DirectionalSpreadStrategy(
            fast=p.get("fast", 20),
            slow=p.get("slow", 100),
            iv=p.get("iv", 0.20),
            rate=p.get("rate", 0.04),
        )

    if n == "unified_breakout_pullback":
        return UnifiedBreakoutPullbackStrategy(
            fast=p.get("fast", 20),
            slow=p.get("slow", 100),
            regime_fast=p.get("regime_fast", 50),
            regime_slow=p.get("regime_slow", 200),
            breakout_lookback=p.get("breakout_lookback", 20),
            pullback_ema=p.get("pullback_ema", 21),
            iv=p.get("iv", 0.20),
            rate=p.get("rate", 0.04),
        )

    if n == "humbled_style":
        return HumbledStyleStrategy(
            fast=p.get("fast", 10),
            slow=p.get("slow", 30),
            regime_fast=p.get("regime_fast", 50),
            regime_slow=p.get("regime_slow", 200),
            breakout_lookback=p.get("breakout_lookback", 20),
            pullback_ema=p.get("pullback_ema", 9),
            atr_len=p.get("atr_len", 14),
            range_expansion_mult=p.get("range_expansion_mult", 1.1),
            iv=p.get("iv", 0.20),
            rate=p.get("rate", 0.04),
        )

    raise ValueError(f"Unknown strategy: {name}")
