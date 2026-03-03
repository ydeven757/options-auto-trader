# PRD: Daily Total P/L Rollup (Timezone-safe)

## 1) Problem / Goal
Current options reporting logs one row per symbol execution in `results/daily_report.csv`, but there is no single authoritative daily total across all configured symbols. We need a reliable daily rollup that is timezone-safe and cron-friendly.

## 2) Scope
- Add daily aggregation artifact for options runs.
- Compute per-day totals across all symbols from `daily_report.csv`.
- Support configurable reporting timezone (default from project timezone).
- Expose CLI command to print today’s and latest completed day’s totals.

## 3) Non-goals
- No strategy logic changes.
- No broker/live PnL reconciliation.
- No UI/dashboard.

## 4) User impact
- Operator can quickly answer: “What is today’s options P/L?”
- Daily cron output becomes easier to understand and share.

## 5) Technical approach
1. Keep existing per-run append in `results/daily_report.csv`.
2. Add aggregator that groups rows by local date in configured timezone.
3. Write/refresh `results/daily_totals.csv` with columns:
   - `date_local`
   - `timezone`
   - `symbols_count`
   - `total_start_equity`
   - `total_end_equity`
   - `total_daily_pnl`
   - `total_daily_roi_pct`
   - `total_trades`
   - `total_risk_skips`
4. Add CLI command:
   - `report-daily-total` (prints today + latest completed day if exists).
5. Keep logic idempotent; reruns should regenerate same daily totals from source rows.

## 6) Risks and mitigations
- **Timezone boundary errors** → use timezone-aware parsing and explicit timezone conversion.
- **Partial-day noise due to symbol chunking** → report symbols_count and keep both “today so far” and “latest completed day” outputs.
- **CSV schema drift** → validate required fields and fail with clear message.

## 7) Acceptance criteria
- `results/daily_totals.csv` is generated from `daily_report.csv`.
- Totals reflect sum across symbols for each local day.
- CLI prints readable totals without crashing when data is missing.
- Works with timeout-safe chunked symbol runs.

## 8) Validation plan
1. Run one backtest batch:
   - `PYTHONPATH=src python -m options_trader.main backtest --config configs/default.yaml`
2. Generate totals report:
   - `PYTHONPATH=src python -m options_trader.main report-daily-total --config configs/default.yaml`
3. Verify artifact:
   - `tail -n 20 results/daily_totals.csv`
4. Verify timezone behavior by checking day grouping around UTC/local boundaries.
