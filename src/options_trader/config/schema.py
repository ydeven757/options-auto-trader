from pydantic import BaseModel
from typing import Dict, Any, List, Optional


class TradingConfig(BaseModel):
    symbols: List[str]
    initial_cash: float = 2000.0
    max_risk_per_trade_pct: float = 0.02
    max_daily_loss_pct: float = 0.04


class StrategyConfig(BaseModel):
    active: str = "directional_spread"
    params: Dict[str, Dict[str, Any]] = {}


class DataConfig(BaseModel):
    provider: str = "yfinance"
    fallback_providers: List[str] = []
    cache_enabled: bool = True
    cache_dir: str = "results/cache"
    cache_ttl_live_minutes: int = 60
    cache_ttl_bars_hours: int = 24
    cache_keep_historical_forever: bool = True
    start_date: str = "2010-01-01"
    end_date: Optional[str] = None
    timeframe: str = "1d"


class BacktestConfig(BaseModel):
    commission_per_contract: float = 0.65
    slippage_pct_mid: float = 0.10
    trade_every_n_days: int = 2
    min_contract_risk: float = 5.0
    max_contracts: int = 10
    use_option_history: bool = False
    symbols_per_run: int = 1


class PaperConfig(BaseModel):
    enabled: bool = True
    run_mode: str = "daily"


class AppConfig(BaseModel):
    trading: TradingConfig
    strategy: StrategyConfig
    data: DataConfig
    backtest: BacktestConfig
    paper: PaperConfig
