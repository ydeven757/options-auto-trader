from __future__ import annotations

from datetime import datetime, timezone
import pandas as pd

from options_trader.options.contracts import OptionLeg, VerticalSpread
from options_trader.options.pricing import bs_price, bs_delta


class DirectionalSpreadStrategy:
    """Trend signal -> bull call spread / bear put spread.

    Uses real options chain when provided; falls back to synthetic BS legs.
    """

    def __init__(self, fast: int = 20, slow: int = 100, iv: float = 0.20, rate: float = 0.04):
        self.fast = fast
        self.slow = slow
        self.iv = iv
        self.rate = rate

    def _signal(self, bars: pd.DataFrame) -> int:
        if len(bars) < self.slow:
            return 0
        f = bars["close"].rolling(self.fast).mean().iloc[-1]
        s = bars["close"].rolling(self.slow).mean().iloc[-1]
        return 1 if f > s else (-1 if f < s else 0)

    def _select_by_delta(self, chain: pd.DataFrame, target_abs_delta: float, option_type: str, spot: float, t: float):
        df = chain.copy()
        df = df[(df["bid"] > 0) & (df["ask"] > 0)]
        if df.empty:
            return None

        def _delta(row):
            iv = float(row.get("impliedVolatility", self.iv) or self.iv)
            return bs_delta(spot, float(row["strike"]), t, self.rate, max(iv, 0.05), option_type)

        df["delta"] = df.apply(_delta, axis=1)
        if option_type == "call":
            df["delta_abs_err"] = (df["delta"] - target_abs_delta).abs()
        else:
            df["delta_abs_err"] = (df["delta"].abs() - target_abs_delta).abs()

        row = df.sort_values(["delta_abs_err", "volume"], ascending=[True, False]).iloc[0]
        return row

    def propose_trade(
        self,
        symbol: str,
        bars: pd.DataFrame,
        expiry: str = "30D",
        calls: pd.DataFrame | None = None,
        puts: pd.DataFrame | None = None,
        target_delta: float = 0.35,
    ) -> VerticalSpread | None:
        sig = self._signal(bars)
        if sig == 0:
            return None

        spot = float(bars["close"].iloc[-1])
        t = 30 / 365

        if calls is not None and puts is not None:
            if sig > 0:
                long = self._select_by_delta(calls, target_delta, "call", spot, t)
                if long is None:
                    return None
                # short call further OTM
                c2 = calls[calls["strike"] > float(long["strike"])].copy()
                c2 = c2[(c2["bid"] > 0) & (c2["ask"] > 0)]
                if c2.empty:
                    return None
                short = c2.sort_values("strike").iloc[0]
                p_long = float((long["bid"] + long["ask"]) / 2)
                p_short = float((short["bid"] + short["ask"]) / 2)
                return VerticalSpread(
                    underlying=symbol,
                    direction="bullish",
                    long_leg=OptionLeg(symbol, expiry, float(long["strike"]), "call", "buy", p_long, contract_symbol=str(long.get("contractSymbol")) if "contractSymbol" in long else None),
                    short_leg=OptionLeg(symbol, expiry, float(short["strike"]), "call", "sell", p_short, contract_symbol=str(short.get("contractSymbol")) if "contractSymbol" in short else None),
                )

            long = self._select_by_delta(puts, target_delta, "put", spot, t)
            if long is None:
                return None
            p2 = puts[puts["strike"] < float(long["strike"])].copy()
            p2 = p2[(p2["bid"] > 0) & (p2["ask"] > 0)]
            if p2.empty:
                return None
            short = p2.sort_values("strike", ascending=False).iloc[0]
            p_long = float((long["bid"] + long["ask"]) / 2)
            p_short = float((short["bid"] + short["ask"]) / 2)
            return VerticalSpread(
                underlying=symbol,
                direction="bearish",
                long_leg=OptionLeg(symbol, expiry, float(long["strike"]), "put", "buy", p_long, contract_symbol=str(long.get("contractSymbol")) if "contractSymbol" in long else None),
                short_leg=OptionLeg(symbol, expiry, float(short["strike"]), "put", "sell", p_short, contract_symbol=str(short.get("contractSymbol")) if "contractSymbol" in short else None),
            )

        # fallback synthetic
        step = max(1.0, round(spot * 0.01))
        if sig > 0:
            k1, k2 = round(spot), round(spot + 2 * step)
            p1 = bs_price(spot, k1, t, self.rate, self.iv, "call")
            p2 = bs_price(spot, k2, t, self.rate, self.iv, "call")
            return VerticalSpread(
                underlying=symbol,
                direction="bullish",
                long_leg=OptionLeg(symbol, expiry, k1, "call", "buy", p1),
                short_leg=OptionLeg(symbol, expiry, k2, "call", "sell", p2),
            )

        k1, k2 = round(spot), round(spot - 2 * step)
        p1 = bs_price(spot, k1, t, self.rate, self.iv, "put")
        p2 = bs_price(spot, k2, t, self.rate, self.iv, "put")
        return VerticalSpread(
            underlying=symbol,
            direction="bearish",
            long_leg=OptionLeg(symbol, expiry, k1, "put", "buy", p1),
            short_leg=OptionLeg(symbol, expiry, k2, "put", "sell", p2),
        )
