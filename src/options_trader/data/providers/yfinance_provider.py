from __future__ import annotations

from datetime import datetime, timezone
import time
import pandas as pd
import yfinance as yf

from .base import OptionsDataProvider


class YFinanceOptionsProvider(OptionsDataProvider):
    def _retry(self, fn, attempts: int = 4, base_sleep: float = 1.0):
        last = None
        for k in range(attempts):
            try:
                return fn()
            except Exception as e:
                last = e
                if "RateLimit" in type(e).__name__ or "Too Many Requests" in str(e):
                    time.sleep(base_sleep * (k + 1))
                    continue
                raise
        raise last

    def get_underlying_bars(self, symbol: str, start_date: str, end_date: str | None, timeframe: str) -> pd.DataFrame:
        t = yf.Ticker(symbol)
        h = self._retry(lambda: t.history(start=start_date, end=end_date, interval=timeframe, auto_adjust=False))
        if h is None or h.empty:
            raise ValueError(f"No underlying data for {symbol}")
        h = h.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
        h = h[["open", "high", "low", "close", "volume"]]
        h.index = pd.to_datetime(h.index).tz_localize(None)
        return h

    def pick_expiry(self, symbol: str, min_dte: int = 14, max_dte: int = 45) -> str:
        tk = yf.Ticker(symbol)
        exps = self._retry(lambda: tk.options) or []
        if not exps:
            raise ValueError(f"No option expirations found for {symbol}")

        now = datetime.now(timezone.utc)

        def parse(e: str):
            return datetime.strptime(e, "%Y-%m-%d").replace(tzinfo=timezone.utc)

        scored = []
        target = (min_dte + max_dte) // 2
        for e in exps:
            dte = (parse(e) - now).days
            if min_dte <= dte <= max_dte:
                scored.append((abs(dte - target), e))

        if scored:
            scored.sort(key=lambda x: x[0])
            return scored[0][1]

        future = [e for e in exps if (parse(e) - now).days >= 1]
        return future[0] if future else exps[0]

    def pick_expiry_at(self, symbol: str, asof_date: str, min_dte: int, max_dte: int) -> str:
        # yfinance does not support historical chain snapshots; use live nearest expiry
        return self.pick_expiry(symbol, min_dte, max_dte)

    def get_option_chain(self, symbol: str, expiry: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        tk = yf.Ticker(symbol)
        chain = self._retry(lambda: tk.option_chain(expiry))
        return chain.calls.copy(), chain.puts.copy()

    def get_option_chain_at(self, symbol: str, expiry: str, asof_date: str, spot: float | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
        # fallback to live chain only
        return self.get_option_chain(symbol, expiry)
