# Quant Work

## Purpose

Define the quant work needed to operationalize the Goldbach strategy + automation,
document what's done, what can be done now, and where the gaps are.

> **Strategy reference:** See `STRATEGY_DETAILS.md` for the complete strategy bible
> (GB/CE times, algo paths, trading rules, signal flow, implementation spec).

---

## Current State (Done)

- Goldbach time rules implemented (35 +-1) with Zurich preference.
- **29 is now recognized as a valid target** (35 is CE of 29; 35 has highest priority, 29 is P2). See `STRATEGY_DETAILS.md` Section 3.1.
- PD arrays implemented: FVG, Order Block, Rejection Block.
- Goldbach swing detection implemented (local extrema at GB times).
- Deterministic baseline dataset + golden tests added (synthetic).
- Signal generation and basic tests added.
- Minimal data_feed + alerts stubs for coherence.
- Full GB/CE time table, algo path definitions, and priority hierarchy documented in `STRATEGY_DETAILS.md`.

---

## Quant Work Matrix

### Phase 0: Statistical Validation (Does the Edge Exist?)

| Area | What to do | Inputs needed | Gaps / Blockers | Status |
|------|-----------|---------------|-----------------|--------|
| **GB/CE time clustering hypothesis** | Test whether swing highs/lows cluster at GB/CE times more than random chance. Chi-squared or permutation test against uniform distribution. This is the single most important quant task — everything else is engineering on an unvalidated premise. | 3-6 months of 1-min NQ/MNQ OHLC data | Real market data not sourced | **Not started** |
| **35 vs 29 hit rate comparison** | Compare swing formation frequency and reversal success rate at 35 vs 29. Validates the P1 > P2 priority assertion. | Same dataset as above | Depends on data sourcing | **Not started** |
| **Session performance split** | Does London outperform NY AM? Are there intra-session dead zones? Different risk parameters per session may be warranted. | Same dataset, session-tagged | Depends on data sourcing | **Not started** |
| **Sample size requirement** | At 2-6 trades/day, need ~100 trades minimum for statistical significance. That's 1-2 months of data. Define minimum sample before drawing conclusions. | None (calculation only) | N/A | **Not started** |

### Phase 1: Rule Encoding (Make It Deterministic)

| Area | What to do | Inputs needed | Gaps / Blockers | Status |
|------|-----------|---------------|-----------------|--------|
| Baseline dataset (27m) | Build fixed OHLC dataset + golden expectations | CSV data (synthetic or broker export) | Real market data not sourced | Done (synthetic) |
| Signal validity testing | Golden tests for time+PD array + swing override | Expected signals + time windows | Rule specifics still fuzzy (turtle soup, displacement) | Partial |
| Goldbach swing logic | Encode swing detection with GB time filter | Lookback + min distance | Exact swing definition not finalized | Partial |
| Algo-path rules | Encode 29/35 priority + path start/end filter | Formal definition of "begin/end" (see `STRATEGY_DETAILS.md` Section 7) | Needs explicit rule mapping | **Not started** |
| Algo-path sequence detection | Determine which path (1 or 2) the market is currently running by tracking the last 2-3 GB swings and matching against path sequences | Swing history + path definitions | Detection heuristic not defined | **Not started** |
| Turtle soup vs displacement | Classify false break vs continuation at 29/35 levels | Threshold definitions (points, candles, time) | Not defined yet | **Not started** |
| CE-time integration | Add CE time filters/confirmations across all 10 CE values | Exact CE usage (entry vs confirm) | Not defined yet | **Not started** |
| Priority weighting | Implement P1(35) > P2(29) > P3(algo start/end) > P4(mid-algo) scoring | Priority hierarchy from `STRATEGY_DETAILS.md` Section 3.1 | Needs validation from Phase 0 | **Not started** |
| Risk model | R:R, max loss, cooldowns, per-session limits | Risk parameters (defaults in `config/settings.yaml`) | Defaults exist; no backtest validation | Partial |
| Decision log (JSONL) | Emit compact log for every signal: inputs, arrays, config hash, output. Required for determinism and replay. | Log schema definition | Not started | **Not started** |

### Phase 2: Backtest & Validation

| Area | What to do | Inputs needed | Gaps / Blockers | Status |
|------|-----------|---------------|-----------------|--------|
| Data ingestion pipeline | Deterministic CSV -> aligned 27-min + 1-min bars with timezone normalization | CSV exports from broker or data vendor | No ingest pipeline or scheduler | Partial (CSV loading + 27m alignment done) |
| Backtest harness | Run strategy over historical data with realistic execution model | OHLC data + finalized rules | No data source; rules not final | **Not started** |
| Execution model | Slippage model (1-2 ticks for MNQ), commission ($0.52/contract), realistic fill assumptions. MNQ has good liquidity but entries at GB times may cluster with other participants. | Broker fee schedule | Not modeled | **Not started** |
| Out-of-sample validation | Train rules on period A, test on period B. Prevents curve-fitting. Minimum 60/40 or 70/30 split. | Sufficient historical data (3+ months) | Depends on data sourcing | **Not started** |
| Performance metrics | Sharpe ratio, max drawdown, profit factor, win rate by signal strength (WEAK/MODERATE/STRONG/PREMIUM), hit rate at 29 vs 35, session-level P&L distribution, expectancy per trade, consecutive loss streaks | Backtest results | Backtest not running | **Not started** |

### Phase 3: Automation & Execution

| Area | What to do | Inputs needed | Gaps / Blockers | Status |
|------|-----------|---------------|-----------------|--------|
| Automation/alerts | Trigger signal -> notify via Telegram/Discord | Destination endpoints (bot token, chat ID) | Only stubbed | **Not started** |
| Live data feed | WebSocket connection to Tradovate for real-time 1-min bars | Broker API credentials | Not started | **Not started** |
| Paper trade logger | Record simulated trades against live data without execution | Live data feed working | Depends on data feed | **Not started** |
| Execution integration | Broker API for order placement | API keys + broker choice (Tradovate) | Out of scope until backtest validates edge | **Not started** |

---

## Gaps to Resolve (Blocking)

### Strategy Definition Gaps (need your input)

1. **Exact swing definition** — lookback candles, minimum points separation.
2. **Turtle soup vs clean displacement criteria** — how many points/candles confirm a false break vs continuation?
3. **CE time usage** — are CE times triggerable entries or confirmation only?
4. **Algo-path start/end definition** — how do we detect which path is active and where we are in it?
5. **Session exclusions** — any no-trade windows within London or NY AM (e.g. high-impact news)?
6. **CE-89 value** — mathematically (83+97)/2 = 90, but listed as 89. Intentional (89 is prime) or error?

### Data Gaps (need sourcing)

7. **Real market OHLC source** — need 3-6 months of NQ/MNQ 1-min data for statistical validation and backtesting. Options: Tradovate export, TradingView export, or data vendor (Polygon.io, Databento, FirstRate Data).
8. **27-min bar alignment validation** — verify that `data_feed.align_27min_bars()` produces correct boundaries against a known broker chart.

### Quant Gaps (need analysis)

9. **GB/CE clustering hypothesis unvalidated** — the most critical gap. The entire strategy rests on the premise that swing highs/lows form at GB/CE times more often than chance. This must be tested before building more infrastructure.
10. **No Monte Carlo or walk-forward analysis planned** — needed to validate that results aren't curve-fitted.

---

## Next Actions (Recommended Priority Order)

1. **Source real NQ/MNQ 1-min OHLC data** (3-6 months minimum). This unblocks everything in Phase 0 and Phase 2.
2. **Run GB/CE clustering hypothesis test** on real data. If the edge doesn't exist statistically, the strategy needs rethinking before more code is written.
3. **Decide the 6 strategy definition gaps** (swing definition, turtle soup, CE usage, algo path detection, session exclusions, CE-89).
4. **Extend `goldbach_time.py`** to support 29 + full GB/CE table (P0 code gap from `STRATEGY_DETAILS.md`).
5. **Encode algo-path start/end rules** formally in a new `src/algo_path.py` module.
6. **Add decision log (JSONL)** for determinism and replay capability.
7. **Build backtest harness** with execution model (slippage + commissions).
8. **Run out-of-sample validation** — do not trust in-sample results alone.
