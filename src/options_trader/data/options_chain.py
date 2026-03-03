from __future__ import annotations

from datetime import datetime, timezone
import pandas as pd
import yfinance as yf


def _parse_expiry(exp: str) -> datetime:
    return datetime.strptime(exp, "%Y-%m-%d").replace(tzinfo=timezone.utc)


def pick_expiry(symbol: str, min_dte: int = 14, max_dte: int = 45) -> str:
    tk = yf.Ticker(symbol)
    exps = tk.options or []
    if not exps:
        raise ValueError(f"No option expirations found for {symbol}")

    now = datetime.now(timezone.utc)
    scored = []
    for e in exps:
        dt = _parse_expiry(e)
        dte = (dt - now).days
        if dte >= min_dte and dte <= max_dte:
            scored.append((abs(dte - ((min_dte + max_dte) // 2)), e))

    if scored:
        scored.sort(key=lambda x: x[0])
        return scored[0][1]

    # fallback nearest future expiry
    future = [e for e in exps if (_parse_expiry(e) - now).days >= 1]
    return future[0] if future else exps[0]


def get_option_chain(symbol: str, expiry: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    tk = yf.Ticker(symbol)
    chain = tk.option_chain(expiry)
    calls = chain.calls.copy()
    puts = chain.puts.copy()
    return calls, puts
