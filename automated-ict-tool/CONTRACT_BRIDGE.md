# Contract Bridge: automated-goldbach -> automated-ict-tool

This file defines the bridge contract between the private engine and the product layer.

## Boundary Rule

- `automated-goldbach` remains the execution/research engine.
- `automated-ict-tool` consumes exported artifacts and contract schemas.
- No direct runtime dependency is required today.

## Shared Contracts

- `contracts/primitive_event.schema.json`
- `contracts/backtest_run.schema.json`

## Expected Goldbach Artifact Set

From each run folder:

- `validation_report.json`
- `signals.csv`
- `backtest_summary.json`
- `trade_log.csv`
- `equity_curve.csv`
- `paper_orders.csv` (optional per run)

## Productization Path

1. Goldbach writes deterministic artifacts.
2. ICT tool ingests artifacts into attribution/reporting.
3. Future: migrate contracts to a dedicated shared package when both codebases become active runtimes.
