from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
import requests
import pandas as pd

from .base import OptionsDataProvider
from options_trader.options.pricing import bs_price


class PolygonOptionsProvider(OptionsDataProvider):
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.polygon.io"):
        self.api_key = api_key or os.getenv("POLYGON_API_KEY")
        if not self.api_key:
            raise ValueError("POLYGON_API_KEY not set. Configure env var or pass api_key.")
        self.base_url = base_url.rstrip("/")

    def _get(self, path: str, params: dict | None = None) -> dict:
        q = dict(params or {})
        q["apiKey"] = self.api_key
        r = requests.get(f"{self.base_url}{path}", params=q, timeout=30)
        r.raise_for_status()
        return r.json()

    def get_underlying_bars(self, symbol: str, start_date: str, end_date: str | None, timeframe: str) -> pd.DataFrame:
        if timeframe not in ("1d", "1day", "day"):
            raise ValueError("Polygon adapter currently supports daily timeframe only")
        end = end_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        j = self._get(f"/v2/aggs/ticker/{symbol}/range/1/day/{start_date}/{end}", params={"adjusted": "true", "limit": 50000})
        rows = j.get("results", [])
        if not rows:
            raise ValueError(f"No Polygon underlying data for {symbol}")
        df = pd.DataFrame(rows)
        df["t"] = pd.to_datetime(df["t"], unit="ms", utc=True).dt.tz_localize(None)
        out = pd.DataFrame({"open": df["o"], "high": df["h"], "low": df["l"], "close": df["c"], "volume": df.get("v", 0)}, index=df["t"])
        return out

    def pick_expiry(self, symbol: str, min_dte: int = 14, max_dte: int = 45) -> str:
        now = datetime.now(timezone.utc).date().strftime("%Y-%m-%d")
        return self.pick_expiry_at(symbol, now, min_dte, max_dte)

    def pick_expiry_at(self, symbol: str, asof_date: str, min_dte: int = 14, max_dte: int = 45) -> str:
        base = datetime.strptime(asof_date, "%Y-%m-%d").date()
        d1 = (base + timedelta(days=min_dte)).strftime("%Y-%m-%d")
        d2 = (base + timedelta(days=max_dte)).strftime("%Y-%m-%d")
        j = self._get(
            "/v3/reference/options/contracts",
            params={
                "underlying_ticker": symbol,
                "as_of": asof_date,
                "expiration_date.gte": d1,
                "expiration_date.lte": d2,
                "limit": 1000,
                "sort": "expiration_date",
                "order": "asc",
            },
        )
        items = j.get("results", [])
        if not items:
            raise ValueError(f"No suitable expiry for {symbol} on {asof_date}")
        return items[0]["expiration_date"]

    def _contracts_for_expiry(self, symbol: str, expiry: str, asof_date: str) -> list[dict]:
        j = self._get(
            "/v3/reference/options/contracts",
            params={
                "underlying_ticker": symbol,
                "as_of": asof_date,
                "expiration_date": expiry,
                "limit": 1000,
                "sort": "strike_price",
                "order": "asc",
            },
        )
        return j.get("results", [])

    def get_option_close_on(self, contract_symbol: str, date_yyyy_mm_dd: str) -> float | None:
        if not contract_symbol:
            return None
        j = self._get(
            f"/v2/aggs/ticker/{contract_symbol}/range/1/day/{date_yyyy_mm_dd}/{date_yyyy_mm_dd}",
            params={"adjusted": "true", "limit": 1},
        )
        rows = j.get("results", [])
        if not rows:
            return None
        return float(rows[0].get("c"))

    def get_option_chain(self, symbol: str, expiry: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return self.get_option_chain_at(symbol, expiry, now)

    def get_option_chain_at(self, symbol: str, expiry: str, asof_date: str, spot: float | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
        contracts = self._contracts_for_expiry(symbol, expiry, asof_date)
        if not contracts:
            raise ValueError(f"No contracts for {symbol} {expiry} @ {asof_date}")

        if spot is None:
            ub = self.get_underlying_bars(symbol, (datetime.strptime(asof_date, '%Y-%m-%d').date() - timedelta(days=10)).strftime('%Y-%m-%d'), asof_date, '1d')
            spot = float(ub['close'].iloc[-1])

        # reduce contract fetch load: keep strikes within ±15% around spot
        lo, hi = spot * 0.85, spot * 1.15
        rows = []
        for it in contracts:
            strike = float(it.get("strike_price") or 0.0)
            if strike < lo or strike > hi:
                continue
            ctype = str(it.get("contract_type", "")).lower()
            if ctype not in ("call", "put"):
                continue
            ticker = it.get("ticker")
            close = self.get_option_close_on(ticker, asof_date)
            if close is None:
                # conservative BS fallback for missing print
                exp_dt = datetime.strptime(expiry, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                t = max((exp_dt - datetime.now(timezone.utc)).days, 1) / 365
                close = bs_price(spot, strike, t, 0.04, 0.20, ctype)
            bid = max(0.01, float(close) * 0.98)
            ask = max(bid + 0.01, float(close) * 1.02)
            rows.append(
                {
                    "contractSymbol": ticker,
                    "strike": strike,
                    "bid": bid,
                    "ask": ask,
                    "lastPrice": float(close),
                    "impliedVolatility": 0.20,
                    "volume": 0,
                    "openInterest": 0,
                    "inTheMoney": (spot > strike) if ctype == "call" else (spot < strike),
                    "contractType": ctype,
                }
            )

        if not rows:
            raise ValueError(f"No chain rows for {symbol} {expiry} @ {asof_date}")

        df = pd.DataFrame(rows)
        calls = df[df["contractType"] == "call"].drop(columns=["contractType"]).reset_index(drop=True)
        puts = df[df["contractType"] == "put"].drop(columns=["contractType"]).reset_index(drop=True)
        return calls, puts
