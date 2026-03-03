from __future__ import annotations
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from rich import print

from options_trader.config.loader import load_config
from options_trader.data.providers.factory import build_data_provider
from options_trader.strategies.factory import build_strategy
from options_trader.backtest.engine import run_backtest
from options_trader.paper.daily import run_paper_daily


def _append_daily_report(*, symbol: str, start: float, end: float, trades: int, risk_skips: int):
    out_path = Path("results/daily_report.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pnl = end - start
    roi = (pnl / start) * 100 if start else 0.0
    row = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "symbol": symbol,
        "start_equity": f"{start:.6f}",
        "end_equity": f"{end:.6f}",
        "daily_pnl": f"{pnl:.6f}",
        "daily_roi_pct": f"{roi:.6f}",
        "trades": trades,
        "risk_skips": risk_skips,
    }
    write_header = not out_path.exists()
    with out_path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        if write_header:
            w.writeheader()
        w.writerow(row)


def _build_daily_totals(
    daily_report_path: Path,
    daily_totals_path: Path,
    timezone_name: str = "America/Los_Angeles",
):
    if not daily_report_path.exists():
        return

    tz = ZoneInfo(timezone_name)
    rows = []
    with daily_report_path.open("r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            ts = row.get("ts_utc", "")
            if not ts:
                continue
            try:
                dt_utc = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                if dt_utc.tzinfo is None:
                    dt_utc = dt_utc.replace(tzinfo=timezone.utc)
            except Exception:
                continue

            dt_local = dt_utc.astimezone(tz)
            date_local = dt_local.date().isoformat()

            start = float(row.get("start_equity", 0.0) or 0.0)
            end = float(row.get("end_equity", 0.0) or 0.0)
            pnl = float(row.get("daily_pnl", 0.0) or 0.0)
            trades = int(float(row.get("trades", 0) or 0))
            skips = int(float(row.get("risk_skips", 0) or 0))
            symbol = row.get("symbol", "")

            rows.append(
                {
                    "date_local": date_local,
                    "symbol": symbol,
                    "start": start,
                    "end": end,
                    "pnl": pnl,
                    "trades": trades,
                    "risk_skips": skips,
                }
            )

    grouped = {}
    for row in rows:
        d = row["date_local"]
        g = grouped.setdefault(
            d,
            {
                "symbols": set(),
                "total_start": 0.0,
                "total_end": 0.0,
                "total_pnl": 0.0,
                "total_trades": 0,
                "total_risk_skips": 0,
            },
        )
        g["symbols"].add(row["symbol"])
        g["total_start"] += row["start"]
        g["total_end"] += row["end"]
        g["total_pnl"] += row["pnl"]
        g["total_trades"] += row["trades"]
        g["total_risk_skips"] += row["risk_skips"]

    daily_totals_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "date_local",
        "timezone",
        "symbols_count",
        "total_start_equity",
        "total_end_equity",
        "total_daily_pnl",
        "total_daily_roi_pct",
        "total_trades",
        "total_risk_skips",
    ]
    with daily_totals_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for d in sorted(grouped.keys()):
            g = grouped[d]
            roi = (g["total_pnl"] / g["total_start"] * 100) if g["total_start"] else 0.0
            w.writerow(
                {
                    "date_local": d,
                    "timezone": timezone_name,
                    "symbols_count": len(g["symbols"]),
                    "total_start_equity": f"{g['total_start']:.6f}",
                    "total_end_equity": f"{g['total_end']:.6f}",
                    "total_daily_pnl": f"{g['total_pnl']:.6f}",
                    "total_daily_roi_pct": f"{roi:.6f}",
                    "total_trades": g["total_trades"],
                    "total_risk_skips": g["total_risk_skips"],
                }
            )


def cmd_backtest(cfg):
    strategy = build_strategy(cfg.strategy.active, cfg.strategy.params)
    provider = build_data_provider(
        cfg.data.provider,
        cfg.data.fallback_providers,
        cache_enabled=cfg.data.cache_enabled,
        cache_dir=cfg.data.cache_dir,
        cache_ttl_live_minutes=cfg.data.cache_ttl_live_minutes,
        cache_ttl_bars_hours=cfg.data.cache_ttl_bars_hours,
        cache_keep_historical_forever=cfg.data.cache_keep_historical_forever,
    )

    # timeout-safe chunking for cron/daily runs: process only N symbols per invocation
    symbols = list(cfg.trading.symbols)
    chunk_n = max(1, int(getattr(cfg.backtest, "symbols_per_run", len(symbols))))
    state_path = Path("results/backtest_progress.json")
    start_idx = 0
    if state_path.exists():
        try:
            st = json.loads(state_path.read_text(encoding="utf-8"))
            start_idx = int(st.get("next_symbol_idx", 0))
        except Exception:
            start_idx = 0
    if start_idx >= len(symbols):
        start_idx = 0

    run_symbols = symbols[start_idx:start_idx + chunk_n]
    if not run_symbols:
        run_symbols = symbols[:chunk_n]

    print("[bold]Options Backtest Summary[/bold]")
    print(f"[dim]batch: symbols {start_idx}..{start_idx + len(run_symbols) - 1} of {len(symbols)-1}[/dim]")

    engine_provider = provider if getattr(cfg.backtest, "use_option_history", False) else None

    for symbol in run_symbols:
        bars = provider.get_underlying_bars(symbol, cfg.data.start_date, cfg.data.end_date, cfg.data.timeframe)
        out = run_backtest(
            symbol,
            bars,
            strategy,
            cfg.trading.initial_cash,
            commission_per_contract=cfg.backtest.commission_per_contract,
            slippage_pct_mid=cfg.backtest.slippage_pct_mid,
            max_risk_per_trade_pct=cfg.trading.max_risk_per_trade_pct,
            provider=engine_provider,
            trade_every_n_days=cfg.backtest.trade_every_n_days,
            min_contract_risk=cfg.backtest.min_contract_risk,
            max_contracts=cfg.backtest.max_contracts,
        )
        start = cfg.trading.initial_cash
        end = float(out['equity'].iloc[-1]) if not out.empty else start
        pnl = end - start
        roi = (pnl / start) * 100 if start else 0.0
        trades = int((out['action'].isin(['bullish','bearish'])).sum()) if not out.empty else 0
        risk_skips = int((out['action'] == 'risk_skip').sum()) if not out.empty else 0
        _append_daily_report(symbol=symbol, start=start, end=end, trades=trades, risk_skips=risk_skips)
        print(f"\n[cyan]{symbol}[/cyan] start={start:.2f} end={end:.2f} pnl={pnl:.2f} roi={roi:.2f}% trades={trades} risk_skips={risk_skips}")

    next_idx = start_idx + len(run_symbols)
    if next_idx >= len(symbols):
        next_idx = 0
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps({"next_symbol_idx": next_idx}, indent=2), encoding="utf-8")
    print(f"\n[dim]next_symbol_idx={next_idx} (saved to {state_path})[/dim]")


def cmd_report_today(cfg):
    p = Path("results/daily_report.csv")
    if not p.exists():
        print("[yellow]No daily report found yet.[/yellow]")
        return

    today = datetime.now(timezone.utc).date().isoformat()
    rows = []
    with p.open("r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            ts = row.get("ts_utc", "")
            if ts.startswith(today):
                rows.append(row)

    if not rows:
        print(f"[yellow]No rows for today ({today} UTC) in {p}.[/yellow]")
        return

    total_start = 0.0
    total_end = 0.0
    total_pnl = 0.0
    total_trades = 0
    total_skips = 0

    print("[bold]Options Daily Report (Today)[/bold]")
    for row in rows:
        symbol = row.get("symbol", "?")
        start = float(row.get("start_equity", 0.0) or 0.0)
        end = float(row.get("end_equity", 0.0) or 0.0)
        pnl = float(row.get("daily_pnl", 0.0) or 0.0)
        roi = float(row.get("daily_roi_pct", 0.0) or 0.0)
        trades = int(float(row.get("trades", 0) or 0))
        skips = int(float(row.get("risk_skips", 0) or 0))
        total_start += start
        total_end += end
        total_pnl += pnl
        total_trades += trades
        total_skips += skips
        print(f"[cyan]{symbol}[/cyan] start={start:.2f} end={end:.2f} pnl={pnl:.2f} roi={roi:.2f}% trades={trades} risk_skips={skips}")

    total_roi = (total_pnl / total_start * 100) if total_start else 0.0
    print(f"\n[bold]TOTAL[/bold] start={total_start:.2f} end={total_end:.2f} pnl={total_pnl:.2f} roi={total_roi:.2f}% trades={total_trades} risk_skips={total_skips}")


def cmd_paper_daily(cfg):
    strategy = build_strategy(cfg.strategy.active, cfg.strategy.params)
    provider = build_data_provider(
        cfg.data.provider,
        cfg.data.fallback_providers,
        cache_enabled=cfg.data.cache_enabled,
        cache_dir=cfg.data.cache_dir,
        cache_ttl_live_minutes=cfg.data.cache_ttl_live_minutes,
        cache_ttl_bars_hours=cfg.data.cache_ttl_bars_hours,
        cache_keep_historical_forever=cfg.data.cache_keep_historical_forever,
    )
    rows = run_paper_daily(cfg, provider, strategy)
    print("[bold]Options Paper Daily Complete[/bold]")
    for r in rows:
        print(r)


def main():
    parser = argparse.ArgumentParser(description="Options Auto Trader")
    parser.add_argument("command", choices=["backtest", "paper-daily", "report-today"])
    parser.add_argument("--config", default="configs/default.yaml")
    args = parser.parse_args()

    cfg = load_config(args.config)
    if args.command == "backtest":
        cmd_backtest(cfg)
    elif args.command == "paper-daily":
        cmd_paper_daily(cfg)
    elif args.command == "report-today":
        cmd_report_today(cfg)


if __name__ == "__main__":
    main()
