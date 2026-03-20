# Automated Goldbach Trading System

A systematic trading engine for NQ futures based on Goldbach time confluence and PD-array context.

## Fast-Track Plan Checklist

### Phase 0: Project setup and tracking
- [x] Standardize session logging workflow in this repo
- [x] Add lightweight templates:
  - `session_capture/session_capture_template.md`
  - `session_summary/session_summary_template.md`
- [x] Initialize `session_summary/agent_session_summary.md`
- [x] Add README section describing append-only session workflow

### Phase 1: Data ingestion and validation (CLI foundation)
- [x] Add CSV ingestion command for FRD-style files
- [x] Validate required schema: `timestamp,open,high,low,close`
- [x] Accept optional columns: `volume`, `open interest`
- [x] Enforce monotonic timestamps + no duplicates
- [x] Add timezone normalization policy in ingest
- [x] Output canonical cleaned file(s) + validation report

### Phase 2: Goldbach signal pipeline completion
- [x] Wire ingest output into signal pipeline
- [x] Confirm current modules run end-to-end (`goldbach_time.py`, `pd_arrays.py`, `signals.py`)
- [ ] Add missing detection pieces beyond current v0 baseline
- [x] Add/update tests for new pipeline logic

### Phase 3: CLI backtest MVP (primary milestone)
- [x] Build `run-backtest` CLI command
- [x] Implement baseline execution model (commission + slippage)
- [x] Produce outputs:
  - `backtest_summary.json`
  - `trade_log.csv`
  - `equity_curve.csv`
- [x] Persist run artifacts under versioned run folders
- [x] Add deterministic regression tests for output shape

### Phase 4: Paper execution layer (CLI)
- [x] Define broker-agnostic execution adapter interface
- [x] Implement paper adapter
- [x] Add minimum risk controls:
  - max position size
  - max daily loss
  - emergency kill switch
- [x] Add order/event audit log (`paper_orders.csv`)

### Phase 5: Minimal web UI MVP (second milestone)
- [x] Stand up local backend API for run orchestration
- [x] Stand up local frontend UI
- [x] UI supports path input + run + result rendering
- [x] Add Docker Compose local run for UI + API

### Phase 6: Productization bridge (`automated-ict-tool`)
- [x] Define shared primitive/event contracts
- [x] Add initial concept-attribution output contract scaffold
- [x] Keep dependency boundaries explicit between projects

## Strategy Overview

The Goldbach edge identifies potential swing points when time-confluence aligns (Zurich clock) and price interacts with higher timeframe PD arrays.

## Installation

```bash
cd automated-goldbach
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## CLI Interface

Entry command:

```bash
goldbach <subcommand> [args]
```

### `ingest-data`
Validate and canonicalize FRD-style CSV input.

```bash
goldbach ingest-data \
  --input /path/to/NQ_1min_sample.csv \
  --output runs/ingest \
  --symbol NQ \
  --input-timezone America/New_York \
  --output-timezone UTC
```

Outputs:
- `NQ_canonical.csv`
- `validation_report.json`

### `run-signals`
Generate signal events from canonical CSV.

```bash
goldbach run-signals \
  --input runs/ingest/NQ_canonical.csv \
  --output runs/signals/signals.csv
```

### `run-backtest`
Run ingest -> signals -> backtest and write versioned artifacts.

```bash
goldbach run-backtest \
  --input /path/to/NQ_1min_sample.csv \
  --output runs \
  --symbol NQ
```

Outputs per run folder:
- `validation_report.json`
- `signals.csv`
- `backtest_summary.json`
- `trade_log.csv`
- `equity_curve.csv`

### `run-paper`
Route signals into paper execution adapter.

```bash
goldbach run-paper \
  --signals runs/<run_id>/signals.csv \
  --output runs/<run_id> \
  --symbol NQ \
  --quantity 1
```

Output:
- `paper_orders.csv`

## Minimal Web UI MVP

Run locally with Docker:

```bash
docker compose up
```

Run on custom ports:

```bash
WEB_PORT=3101 API_PORT=8010 docker compose up -d --build
```

Services:
- API: `http://localhost:8000`
- UI: `http://localhost:3000`

For custom ports, set the API Base URL field in the UI to match your API port (for example `http://localhost:8010`).

API routes:
- `POST /runs`
- `GET /runs/{id}`
- `GET /runs/{id}/results`

## Session Logging Workflow (Append-Only)

Use this for every significant work session.

1. Create a capture file from template:
   - `session_capture/session_capture_template.md`
   - path format: `session_capture/YYYY-MM-DD-session-capture-<topic>.md`
2. Append updates during the session.
3. Add a handoff block to:
   - `session_summary/agent_session_summary.md`
   - using `session_summary/session_summary_template.md`
4. Never rewrite old entries.

## Tests

```bash
PYTHONPATH=. .venv/bin/pytest -q -o cache_dir=/tmp/pytest_cache
```

## Risk Disclaimer

This software is for educational and research purposes only. Trading futures involves substantial risk of loss.
