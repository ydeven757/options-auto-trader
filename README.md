# Options Auto Trader (New Project)

Separate project for SPY/QQQ **options trading** (does not modify `etf-auto-trader`).

## MVP Included
- Unified strategy: **regime filter + breakout + pullback**, mapped to bull call / bear put spreads
- Underlying data feed via `yfinance`
- Real options chain selection (expiry + strike selection from live chain)
- Greeks helper (BS delta) + Black-Scholes pricing
- Backtest runner with slippage/commission-aware repricing proxy
- Daily paper run logger (`results/paper_options_orders.csv`)

## Run
```bash
cd /home/ydeven/.openclaw/workspace/options-auto-trader
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Default provider: yfinance
PYTHONPATH=src python -m options_trader.main backtest --config configs/default.yaml
PYTHONPATH=src python -m options_trader.main paper-daily --config configs/default.yaml
```

## Data Providers
- `yfinance` (default): live chains + underlying bars
- `polygon` (historical-aware adapter):
  - underlying bars via Polygon aggregates
  - expiries/contracts via Polygon references with `as_of`
  - backtest chain-at-date via contract lookup + option daily close endpoint
  - leg exit valuation via option close-on-date when available

To use Polygon, set env var and update config:
```bash
export POLYGON_API_KEY=... 
# in configs/default.yaml -> data.provider: polygon
```

## Provider Failover
You can chain providers so runs continue when one source fails/rate-limits.

Example in config:
```yaml
data:
  provider: polygon
  fallback_providers: [yfinance]
```

Or default conservative mode:
```yaml
data:
  provider: yfinance
  fallback_providers: [polygon]
```

## Local Cache Layer
A filesystem cache is now available and enabled by default:
```yaml
data:
  cache_enabled: true
  cache_dir: results/cache
  cache_ttl_live_minutes: 60
  cache_ttl_bars_hours: 24
  cache_keep_historical_forever: true
```

Cached objects:
- underlying bars (TTL by `cache_ttl_bars_hours`)
- live option chains (TTL by `cache_ttl_live_minutes`)
- historical chain-at-date and option close-on-date (kept forever by default)

## Important
This is still an MVP for architecture/workflow.
- Paper mode now uses **live option chains** from yfinance.
- Backtest still uses a **repricing proxy** (historical option chains are not available directly from yfinance).

Next upgrades:
1. Historical options chain provider (Polygon/ORATS/Databento/etc.)
2. Assignment/exercise and expiry settlement model
3. Greeks-based risk limits and portfolio exposure controls
4. Walk-forward and out-of-sample validation for options-specific logic
