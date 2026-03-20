# Problem Statement

I am transitioning from full-time trading back into DevOps, platform engineering, and automation consulting. I cannot reliably hold the requirements of both domains in working memory, and if I do not sit in front of charts, my trading skill atrophies. The only way to integrate both is to make the trading system deterministic and automated enough to run without constant manual attention.

The current codebase establishes time-based and price-structure rules, but it is not yet fully deterministic or replayable. It still relies on implicit defaults, lacks consistent input alignment, and has no event log or golden tests that guarantee the same input yields the same output.

# Recommendations (Make It Deterministic and Low-Cognitive-Load)

## 1) Deterministic Inputs
- Lock a single data source and timezone (Zurich or UTC), never mixed.
- Define strict 27-minute bar alignment (exact start/end boundaries).
- Normalize all timestamps before processing.
- Move all thresholds/tolerances into a versioned config file.

## 2) Pure Functions for Decisions
- Remove `datetime.now()` from core signal logic; always inject time.
- Ensure signal generation depends only on explicit inputs.
- Add deterministic sorting/tie-breakers for arrays and signals.

## 3) Replayability and Audit
- Emit a compact decision log for every signal (inputs, arrays, config hash, output).
- Support replay of a time window to verify deterministic behavior.

## 4) Tests that Enforce Determinism
- Golden tests: fixed input data -> exact expected signals.
- Boundary tests: DST, session edges, zero-range candles, missing bars.
- Property tests: Goldbach rules always symmetric under tolerance.

## 5) Strict Separation of Layers
- `data_feed` (ingest and align bars)
- `pd_arrays` (structure detection)
- `signals` (pure decision logic)
- `alerts/execution` (side effects only)

## 6) Guardrails for Unattended Trading
- Max daily loss, max trades per session, cooldown window.
- Disable trading if data quality checks fail.

# Suggested Immediate Changes
1) Refactor time usage in `signals.py` to accept injected timestamps.
2) Add a `data_feed.py` module with deterministic bar alignment rules.
3) Create a `decision_log.jsonl` file for replay and audit.
4) Add golden tests using frozen OHLC data and expected signals.

# Outcome
These changes reduce mental load, make behavior predictable, and allow you to maintain trading performance while focusing on DevOps and platform work.
