# Tasks: Daily Total P/L Rollup (Timezone-safe)

## 1. Add aggregation utility

### 1.1 Implement daily totals builder
- **Files:** `src/options_trader/main.py` (or new helper module under `src/options_trader/reporting/`)
- **Work:**
  - Parse `results/daily_report.csv`
  - Convert `ts_utc` to configured local timezone
  - Group by `date_local`
  - Compute totals and write `results/daily_totals.csv`
- **Validate:**
  - `PYTHONPATH=src python -m options_trader.main report-daily-total --config configs/default.yaml`
- **Expected:** command succeeds; `results/daily_totals.csv` exists.

### 1.2 Add schema validation for required columns
- **Files:** same as above
- **Work:** verify required fields in source CSV; return clear warning when missing.
- **Validate:** run command with current file.
- **Expected:** no warning on healthy file.

## 2. Add CLI command

### 2.1 Add `report-daily-total` entrypoint
- **Files:** `src/options_trader/main.py`
- **Work:** extend argparse choices + handler.
- **Validate:**
  - `PYTHONPATH=src python -m options_trader.main --help`
- **Expected:** command appears in help.

### 2.2 Print “today so far” and “latest completed day”
- **Files:** `src/options_trader/main.py`
- **Work:** human-readable console output with totals.
- **Validate:**
  - `PYTHONPATH=src python -m options_trader.main report-daily-total --config configs/default.yaml`
- **Expected:** prints totals or graceful “no data” notice.

## 3. Integrate into run lifecycle

### 3.1 Refresh totals after each backtest batch
- **Files:** `src/options_trader/main.py`
- **Work:** call aggregation helper at end of `cmd_backtest` after append.
- **Validate:**
  - run `backtest` once
  - inspect `results/daily_totals.csv`
- **Expected:** latest row updates on each run.

## 4. Documentation

### 4.1 Add usage notes
- **Files:** `README.md` (options repo)
- **Work:** add “Daily reporting” section with commands and artifact paths.
- **Validate:** manual read.
- **Expected:** clear operator instructions.

## 5. Final verification

- Run:
  1. `PYTHONPATH=src python -m options_trader.main backtest --config configs/default.yaml`
  2. `PYTHONPATH=src python -m options_trader.main report-today --config configs/default.yaml`
  3. `PYTHONPATH=src python -m options_trader.main report-daily-total --config configs/default.yaml`
  4. `tail -n 20 results/daily_report.csv`
  5. `tail -n 20 results/daily_totals.csv`
- Confirm outputs are timezone-safe, readable, and consistent.

## Rollback notes
- If any regression appears, disable only the new report command and aggregation call; keep existing `backtest`/`report-today` behavior unchanged.
