#!/usr/bin/env python3
from __future__ import annotations

import argparse
import itertools
from pathlib import Path
import pandas as pd

from options_trader.config.loader import load_config
from options_trader.data.providers.factory import build_data_provider
from options_trader.strategies.factory import build_strategy
from options_trader.backtest.engine import run_backtest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/default.yaml")
    ap.add_argument("--start", type=int, default=0, help="start combo index")
    ap.add_argument("--chunk", type=int, default=2, help="number of combos per run")
    ap.add_argument("--out", default="results/risk_sweep_checkpoint.csv")
    args = ap.parse_args()

    cfg = load_config(args.config)
    provider = build_data_provider(
        cfg.data.provider,
        cfg.data.fallback_providers,
        cache_enabled=cfg.data.cache_enabled,
        cache_dir=cfg.data.cache_dir,
        cache_ttl_live_minutes=cfg.data.cache_ttl_live_minutes,
        cache_ttl_bars_hours=cfg.data.cache_ttl_bars_hours,
        cache_keep_historical_forever=cfg.data.cache_keep_historical_forever,
    )
    strategy = build_strategy(cfg.strategy.active, cfg.strategy.params)
    bars = {s: provider.get_underlying_bars(s, cfg.data.start_date, cfg.data.end_date, cfg.data.timeframe) for s in cfg.trading.symbols}

    combos = list(itertools.product([1, 2], [2.0, 5.0], [10, 20], [0.03, 0.05]))
    end = min(args.start + args.chunk, len(combos))

    rows = []
    for idx in range(args.start, end):
        td, mr, mc, rp = combos[idx]
        total_start = 0.0
        total_end = 0.0
        tr = 0
        sk = 0
        by = {}

        for sym in cfg.trading.symbols:
            out = run_backtest(
                sym,
                bars[sym],
                strategy,
                initial_cash=cfg.trading.initial_cash,
                commission_per_contract=cfg.backtest.commission_per_contract,
                slippage_pct_mid=cfg.backtest.slippage_pct_mid,
                max_risk_per_trade_pct=rp,
                provider=None,  # fast tuning path
                trade_every_n_days=td,
                min_contract_risk=mr,
                max_contracts=mc,
            )
            start = cfg.trading.initial_cash
            finish = float(out["equity"].iloc[-1]) if not out.empty else start
            trades = int(out["action"].isin(["bullish", "bearish"]).sum()) if not out.empty else 0
            skips = int((out["action"] == "risk_skip").sum()) if not out.empty else 0
            by[sym] = (finish, trades, skips)
            total_start += start
            total_end += finish
            tr += trades
            sk += skips

        pnl = total_end - total_start
        rows.append(
            {
                "idx": idx,
                "trade_every_n_days": td,
                "min_contract_risk": mr,
                "max_contracts": mc,
                "risk_pct": rp,
                "total_end": total_end,
                "pnl": pnl,
                "roi": pnl / total_start * 100,
                "spy_end": by.get("SPY", (0, 0, 0))[0],
                "qqq_end": by.get("QQQ", (0, 0, 0))[0],
                "trades": tr,
                "risk_skips": sk,
            }
        )

    df = pd.DataFrame(rows)
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    if outp.exists():
        df.to_csv(outp, mode="a", index=False, header=False)
    else:
        df.to_csv(outp, index=False)

    print(f"ran idx {args.start}..{end-1} of {len(combos)-1}")
    print(df.to_string(index=False))
    print(f"next_start={end}")


if __name__ == "__main__":
    main()
