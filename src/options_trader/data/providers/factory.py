from __future__ import annotations

from .yfinance_provider import YFinanceOptionsProvider
from .polygon_provider import PolygonOptionsProvider
from .failover_provider import FailoverOptionsProvider
from .cache_provider import CachedOptionsProvider


def _build_single(name: str):
    n = (name or "yfinance").lower()
    if n == "yfinance":
        return YFinanceOptionsProvider()
    if n == "polygon":
        return PolygonOptionsProvider()
    raise ValueError(f"Unknown options data provider: {name}")


def build_data_provider(
    name: str,
    fallback_providers: list[str] | None = None,
    cache_enabled: bool = True,
    cache_dir: str = "results/cache",
    cache_ttl_live_minutes: int = 60,
    cache_ttl_bars_hours: int = 24,
    cache_keep_historical_forever: bool = True,
):
    fallback_providers = fallback_providers or []
    names = [name] + [x for x in fallback_providers if x and x != name]

    providers = []
    for n in names:
        try:
            providers.append(_build_single(n))
        except Exception:
            continue

    if not providers:
        raise ValueError("No usable data providers. Check provider names and credentials.")

    p = providers[0] if len(providers) == 1 else FailoverOptionsProvider(providers)
    if cache_enabled:
        p = CachedOptionsProvider(
            p,
            cache_dir=cache_dir,
            ttl_live_seconds=max(0, int(cache_ttl_live_minutes)) * 60,
            ttl_bars_seconds=max(0, int(cache_ttl_bars_hours)) * 3600,
            keep_historical_forever=bool(cache_keep_historical_forever),
        )
    return p
