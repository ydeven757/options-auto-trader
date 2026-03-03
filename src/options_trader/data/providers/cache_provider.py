from __future__ import annotations

from pathlib import Path
import hashlib
import time
import pandas as pd

from .base import OptionsDataProvider


def _key(*parts) -> str:
    raw = "|".join(str(p) for p in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


class CachedOptionsProvider(OptionsDataProvider):
    def __init__(
        self,
        upstream: OptionsDataProvider,
        cache_dir: str = "results/cache",
        ttl_live_seconds: int = 3600,
        ttl_bars_seconds: int = 86400,
        keep_historical_forever: bool = True,
    ):
        self.upstream = upstream
        self.root = Path(cache_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.ttl_live_seconds = ttl_live_seconds
        self.ttl_bars_seconds = ttl_bars_seconds
        self.keep_historical_forever = keep_historical_forever

    def _p(self, kind: str, name: str, ext: str = "csv") -> Path:
        d = self.root / kind
        d.mkdir(parents=True, exist_ok=True)
        return d / f"{name}.{ext}"

    def _fresh(self, path: Path, ttl_seconds: int | None) -> bool:
        if not path.exists():
            return False
        if ttl_seconds is None:
            return True
        age = time.time() - path.stat().st_mtime
        return age <= ttl_seconds

    def _ttl_for_chain(self, asof_date: str) -> int | None:
        if asof_date == "live":
            return self.ttl_live_seconds
        if self.keep_historical_forever:
            return None
        return self.ttl_bars_seconds

    def get_underlying_bars(self, symbol: str, start_date: str, end_date: str | None, timeframe: str) -> pd.DataFrame:
        k = _key("bars", symbol, start_date, end_date, timeframe)
        p = self._p("bars", k)
        if self._fresh(p, self.ttl_bars_seconds):
            df = pd.read_csv(p)
            df["date"] = pd.to_datetime(df["date"])
            return df.set_index("date")

        df = self.upstream.get_underlying_bars(symbol, start_date, end_date, timeframe)
        out = df.copy().reset_index().rename(columns={df.index.name or "index": "date"})
        out.to_csv(p, index=False)
        return df

    def pick_expiry(self, symbol: str, min_dte: int, max_dte: int) -> str:
        return self.upstream.pick_expiry(symbol, min_dte, max_dte)

    def pick_expiry_at(self, symbol: str, asof_date: str, min_dte: int, max_dte: int) -> str:
        return self.upstream.pick_expiry_at(symbol, asof_date, min_dte, max_dte)

    def get_option_chain(self, symbol: str, expiry: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        return self.get_option_chain_at(symbol, expiry, "live")

    def get_option_chain_at(self, symbol: str, expiry: str, asof_date: str, spot: float | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
        k = _key("chain", symbol, expiry, asof_date)
        pc = self._p("chain", k + "_calls")
        pp = self._p("chain", k + "_puts")
        ttl = self._ttl_for_chain(asof_date)

        if self._fresh(pc, ttl) and self._fresh(pp, ttl):
            return pd.read_csv(pc), pd.read_csv(pp)

        calls, puts = self.upstream.get_option_chain_at(symbol, expiry, asof_date, spot)
        calls.to_csv(pc, index=False)
        puts.to_csv(pp, index=False)
        return calls, puts

    def get_option_close_on(self, contract_symbol: str, date_yyyy_mm_dd: str) -> float | None:
        k = _key("optclose", contract_symbol, date_yyyy_mm_dd)
        p = self._p("option_close", k, ext="txt")
        ttl = None if self.keep_historical_forever else self.ttl_bars_seconds

        if self._fresh(p, ttl):
            t = p.read_text(encoding="utf-8").strip()
            return None if t == "None" else float(t)

        v = self.upstream.get_option_close_on(contract_symbol, date_yyyy_mm_dd)
        p.write_text("None" if v is None else str(v), encoding="utf-8")
        return v
