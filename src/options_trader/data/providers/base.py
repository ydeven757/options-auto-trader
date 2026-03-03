from __future__ import annotations

from abc import ABC, abstractmethod
import pandas as pd


class OptionsDataProvider(ABC):
    @abstractmethod
    def get_underlying_bars(self, symbol: str, start_date: str, end_date: str | None, timeframe: str) -> pd.DataFrame:
        raise NotImplementedError

    @abstractmethod
    def pick_expiry(self, symbol: str, min_dte: int, max_dte: int) -> str:
        raise NotImplementedError

    def pick_expiry_at(self, symbol: str, asof_date: str, min_dte: int, max_dte: int) -> str:
        return self.pick_expiry(symbol, min_dte, max_dte)

    @abstractmethod
    def get_option_chain(self, symbol: str, expiry: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        raise NotImplementedError

    def get_option_chain_at(self, symbol: str, expiry: str, asof_date: str, spot: float | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
        return self.get_option_chain(symbol, expiry)

    def get_option_close_on(self, contract_symbol: str, date_yyyy_mm_dd: str) -> float | None:
        """Optional hook for historical option close. Return None if unavailable."""
        return None
