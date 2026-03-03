from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

def run_paper_daily(cfg, provider, strategy):
    results = Path("results")
    results.mkdir(parents=True, exist_ok=True)
    orders = results / "paper_options_orders.csv"

    ts = datetime.now(timezone.utc).isoformat()
    rows = []

    for symbol in cfg.trading.symbols:
        bars = provider.get_underlying_bars(symbol, cfg.data.start_date, cfg.data.end_date, cfg.data.timeframe)

        asof = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        expiry = provider.pick_expiry_at(symbol, asof, min_dte=14, max_dte=45)
        calls, puts = provider.get_option_chain_at(symbol, expiry, asof)

        trade = strategy.propose_trade(
            symbol,
            bars.tail(300),
            expiry=expiry,
            calls=calls,
            puts=puts,
            target_delta=0.35,
        )
        if trade is None:
            rows.append({"ts": ts, "symbol": symbol, "action": "hold"})
            continue

        entry_mid = trade.net_debit()
        fill_debit = entry_mid * (1 + cfg.backtest.slippage_pct_mid)
        commission = 2 * cfg.backtest.commission_per_contract  # 2 legs entry

        rows.append(
            {
                "ts": ts,
                "symbol": symbol,
                "action": trade.direction,
                "expiry": trade.long_leg.expiry,
                "long_type": trade.long_leg.option_type,
                "long_strike": trade.long_leg.strike,
                "short_strike": trade.short_leg.strike,
                "entry_mid_debit": entry_mid,
                "entry_fill_debit": fill_debit,
                "entry_commission": commission,
                "max_loss": trade.max_loss(),
                "max_profit": trade.max_profit(),
            }
        )

    df = pd.DataFrame(rows)
    if orders.exists():
        df.to_csv(orders, mode="a", index=False, header=False)
    else:
        df.to_csv(orders, index=False)

    return rows
