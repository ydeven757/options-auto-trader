from __future__ import annotations
import pandas as pd
import yfinance as yf


def get_underlying_bars(symbol: str, start_date: str, end_date: str | None = None, timeframe: str = "1d") -> pd.DataFrame:
    t = yf.Ticker(symbol)
    h = t.history(start=start_date, end=end_date, interval=timeframe, auto_adjust=False)
    if h is None or h.empty:
        raise ValueError(f"No underlying data for {symbol}")
    h = h.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
    h = h[["open", "high", "low", "close", "volume"]]
    h.index = pd.to_datetime(h.index).tz_localize(None)
    return h
