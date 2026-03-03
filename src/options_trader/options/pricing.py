from __future__ import annotations
from math import log, sqrt, exp
from scipy.stats import norm


def _d1(spot: float, strike: float, t: float, r: float, sigma: float) -> float:
    return (log(spot / strike) + (r + 0.5 * sigma * sigma) * t) / (sigma * sqrt(t))


def bs_price(spot: float, strike: float, t: float, r: float, sigma: float, option_type: str) -> float:
    if t <= 0 or sigma <= 0 or spot <= 0 or strike <= 0:
        intrinsic = max(0.0, (spot - strike) if option_type == "call" else (strike - spot))
        return intrinsic
    d1 = _d1(spot, strike, t, r, sigma)
    d2 = d1 - sigma * sqrt(t)
    if option_type == "call":
        return spot * norm.cdf(d1) - strike * exp(-r * t) * norm.cdf(d2)
    return strike * exp(-r * t) * norm.cdf(-d2) - spot * norm.cdf(-d1)


def bs_delta(spot: float, strike: float, t: float, r: float, sigma: float, option_type: str) -> float:
    if t <= 0 or sigma <= 0 or spot <= 0 or strike <= 0:
        if option_type == "call":
            return 1.0 if spot > strike else 0.0
        return -1.0 if spot < strike else 0.0
    d1 = _d1(spot, strike, t, r, sigma)
    if option_type == "call":
        return float(norm.cdf(d1))
    return float(norm.cdf(d1) - 1.0)
