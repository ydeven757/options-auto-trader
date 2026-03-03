from __future__ import annotations

import pandas as pd

from .base import OptionsDataProvider


class FailoverOptionsProvider(OptionsDataProvider):
    def __init__(self, providers: list[OptionsDataProvider]):
        if not providers:
            raise ValueError("FailoverOptionsProvider requires at least one provider")
        self.providers = providers

    def _call(self, method: str, *args, **kwargs):
        last = None
        for p in self.providers:
            fn = getattr(p, method)
            try:
                return fn(*args, **kwargs)
            except Exception as e:
                last = e
                continue
        raise last if last else RuntimeError(f"No providers available for {method}")

    def get_underlying_bars(self, symbol: str, start_date: str, end_date: str | None, timeframe: str) -> pd.DataFrame:
        return self._call("get_underlying_bars", symbol, start_date, end_date, timeframe)

    def pick_expiry(self, symbol: str, min_dte: int, max_dte: int) -> str:
        return self._call("pick_expiry", symbol, min_dte, max_dte)

    def pick_expiry_at(self, symbol: str, asof_date: str, min_dte: int, max_dte: int) -> str:
        return self._call("pick_expiry_at", symbol, asof_date, min_dte, max_dte)

    def get_option_chain(self, symbol: str, expiry: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        return self._call("get_option_chain", symbol, expiry)

    def get_option_chain_at(self, symbol: str, expiry: str, asof_date: str, spot: float | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
        return self._call("get_option_chain_at", symbol, expiry, asof_date, spot)

    def get_option_close_on(self, contract_symbol: str, date_yyyy_mm_dd: str) -> float | None:
        try:
            return self._call("get_option_close_on", contract_symbol, date_yyyy_mm_dd)
        except Exception:
            return None
