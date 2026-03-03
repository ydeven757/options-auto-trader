# AI Dev Workflow (Options Auto Trader)

Use this flow for feature work and hardening.

## 1) Create PRD
Use `create-prd.md` and write:
- `docs/process/PRD-<feature>.md`

Required sections:
- Strategy logic and assumptions
- Data-provider behavior (primary/fallback)
- Cache/TTL behavior
- Timeout and chunk/resume behavior
- Risk controls and constraints
- Validation plan

## 2) Generate Tasks
Use `generate-tasks.md` to create:
- `docs/process/TASKS-<feature>.md`

Require:
- small, testable subtasks
- explicit file paths
- command-level verification

## 3) Execute One Subtask at a Time
For each subtask:
1. code change
2. run targeted command(s)
3. capture result
4. mark done in task doc

## 4) Options-specific Quality Gates
- Provider abstraction remains pluggable (`yfinance`/`polygon` + failover)
- Cache settings respected
- Backtest remains timeout-safe (symbol chunking + resume)
- Daily reporting artifacts update correctly (`results/daily_report.csv`)
- Risk controls are configurable via `configs/default.yaml`

## 5) Done Criteria
- Reproducible command outputs
- No regression in CLI entrypoints
- Cron-friendly runtime
- Clear operator notes in README/docs
