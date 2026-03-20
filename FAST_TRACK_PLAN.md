# Fast-Track Execution Plan (CLI First, Then Web UI)

## Summary

- Skip notebook path.
- Build CLI MVP first.
- Then build minimal Web UI MVP.

## Phase Checklist

### Phase 0: Project Setup and Tracking
- [x] Standardize session logging workflow in this repo
- [x] Add lightweight templates for session capture and summary
- [x] Initialize `session_summary/agent_session_summary.md`
- [x] Add README section describing append-only session workflow

### Phase 1: Data Ingestion and Validation (CLI Foundation)
- [x] Add CSV ingestion command for FRD-style files
- [x] Validate required schema: `timestamp, open, high, low, close`
- [x] Accept optional columns: `volume`, `open interest`
- [x] Enforce monotonic timestamps + no duplicates
- [x] Add timezone normalization policy in ingest
- [x] Output canonical cleaned file(s) + validation report

### Phase 2: Goldbach Signal Pipeline Completion
- [x] Wire ingest output into signal pipeline
- [x] Confirm current modules run end-to-end (`goldbach_time.py`, `pd_arrays.py`, `signals.py`)
- [ ] Add missing detection pieces needed beyond current baseline
- [x] Add/update tests for pipeline additions

### Phase 3: CLI Backtest MVP (Primary Milestone)
- [x] Build `run-backtest` CLI command
- [x] Implement execution model (fees/slippage baseline)
- [x] Produce outputs: summary metrics, trade log, equity curve
- [x] Persist run artifacts under versioned run folder
- [x] Add deterministic regression test for output shape

### Phase 4: Paper Execution Layer (CLI)
- [x] Define broker-agnostic execution adapter interface
- [x] Implement paper adapter
- [x] Add minimum risk controls (position cap, daily loss cap, kill switch)
- [x] Add order/event audit log

### Phase 5: Minimal Web UI MVP (Second Milestone)
- [x] Stand up local backend API for run orchestration
- [x] Stand up local frontend UI
- [x] UI supports run trigger and results display
- [x] Add Docker Compose local run config for UI + API

### Phase 6: Productization Bridge (`automated-ict-tool`)
- [x] Define shared primitive/event contracts
- [x] Add initial bridge artifacts and contract docs
- [x] Keep dependency boundaries explicit between projects

## Notes

- Docker Compose configuration is present and validated via `docker compose config`.
- Runtime startup could not be validated in this session because Docker daemon is not running locally.
