# What Carries Over from automated-goldbach

The `automated-goldbach` codebase is the foundation for this product. Here's exactly what can be reused, what needs generalization, and what's new.

---

## Direct Reuse (Copy + Minor Refactor)

These modules can be lifted almost verbatim into the product's primitives library.

### `src/goldbach_time.py` (329 lines) → `primitives/time/goldbach.py`
- **What it does**: Detects valid Goldbach/CE times based on prime-number-derived rules
- **Reuse level**: 95% — becomes a proprietary TimePrimitive
- **Changes needed**: Wrap in the standard `Primitive` interface (pure function signature)
- **Product note**: This is a **proprietary** primitive not available in any ICT teaching. Premium differentiator.

### `src/pd_arrays.py` (478 lines) → `primitives/pd_arrays/`
- **What it does**: Detects FVG (bullish/bearish), Order Blocks, Rejection Blocks, Goldbach Swings
- **Reuse level**: 80% — split into individual primitive modules
- **Changes needed**:
  - Split monolithic file into `fvg.py`, `order_block.py`, `rejection.py`, `goldbach_swing.py`
  - Add lifecycle tracking (FVG/OB mitigation state — currently detected but not tracked over time)
  - Add confidence scores to each detection
  - Generalize from NQ-specific point thresholds to configurable/ATR-relative thresholds

### `src/data_feed.py` (55 lines) → `data_pipeline/`
- **What it does**: Loads OHLC from CSV, aligns to 27-minute bars
- **Reuse level**: 70%
- **Changes needed**:
  - Add multi-timeframe bar generation (not just 27-min)
  - Add support for multiple data sources (not just CSV)
  - Add timezone handling for multiple instruments (not just Zurich/ET)

### `src/signals.py` (325 lines) → `engine/scoring.py`
- **What it does**: Multi-timeframe confluence engine, signal strength calculation
- **Reuse level**: 60% — the scoring logic is reusable, but the specific Goldbach rules need to be abstracted into the strategy template DSL
- **Changes needed**:
  - Extract the generic "score a set of confluent detections" logic
  - Make the signal strength tiers (WEAK/MODERATE/STRONG/PREMIUM) configurable per strategy
  - Remove Goldbach-specific hardcoding; make it template-driven

### `config/settings.yaml` (108 lines) → `config/`
- **What it does**: Configures sessions, timeframes, PD array thresholds, risk management
- **Reuse level**: 50% — structure is good, values are Goldbach-specific
- **Changes needed**: Generalize into a strategy-template-level config (each strategy has its own settings)

### `tests/` → `tests/`
- **What exists**: Unit tests for time filter, PD arrays, signals; golden baseline tests
- **Reuse level**: 90% — tests for existing primitives carry over directly
- **Changes needed**: Add golden baselines for new primitives as they're built

---

## Needs Generalization

### Signal flow architecture
- **Current**: `time_filter → pd_array_detection → confluence_check → signal_emit`
- **Product needs**: Configurable pipeline where users choose which primitives run and in what order
- **Approach**: Strategy template DSL defines the pipeline; engine executes it

### Timeframe handling
- **Current**: Fixed 27-minute HTF + 1-minute LTF
- **Product needs**: Arbitrary timeframe combinations (M1, M5, M15, H1, H4, D, W — plus custom like 27-min)
- **Approach**: Multi-timeframe bar generator that creates all needed TFs from 1-minute source data

### Instrument handling
- **Current**: NQ-only, with NQ-specific point thresholds (5-point FVG, 20-point displacement)
- **Product needs**: Multi-instrument with per-instrument config (ES has different tick size and typical ranges than NQ)
- **Approach**: Instrument registry with default thresholds per instrument; user can override

---

## New (Must Build From Scratch)

| Component | Exists in Goldbach? | Notes |
|---|---|---|
| Market Structure (BOS/CHoCH/MSS) | No | Core Tier 2 primitive — foundation for most SMC strategies |
| Swing detection | Partially (Goldbach Swing uses time-based swings) | Need generic N-bar confirmed swing detection |
| Liquidity primitives (BSL/SSL/EQH/EQL) | No | Core primitive domain — 7 modules |
| Liquidity sweep / Turtle Soup | Designed but not coded | In `STRATEGY_DETAILS.md` |
| Breaker/Mitigation/Propulsion blocks | No | Extensions of OB lifecycle |
| Kill zones / ICT Macros / Silver Bullet | No (Goldbach times are different) | Standard ICT time concepts |
| AMD / Power of 3 | No | Tier 3 — hard to codify |
| Judas Swing | No | Tier 3 — hard to codify |
| Backtest harness | No | Event-driven backtester with execution model |
| Concept attribution engine | No | The killer feature — systematic enable/disable testing |
| Strategy template DSL | No | The composition language for combining primitives |
| Walk-forward / Monte Carlo | No | Robustness validation suite |
| Web frontend | No (RAG Web UI is separate) | React app for strategy builder |
| Auth / billing / subscription | No | SaaS infrastructure |
| Execution bridge (Tradovate/IBKR) | Stub only | API integration for live trading |
| Export engine (Pine Script/NinjaScript) | No | Code generation from strategy templates |

---

## Migration Path

### Step 1: Fork the primitives
Copy `goldbach_time.py`, `pd_arrays.py` into the new project's `primitives/` directory. Refactor into the standard primitive interface.

### Step 2: Port the test suite
Bring over all existing tests. They become the regression suite for the ported primitives.

### Step 3: Build new primitives alongside
New primitives (BOS, CHoCH, BSL, etc.) follow the same interface as the ported ones. The primitives library grows organically.

### Step 4: Replace signals.py with the template engine
The hardcoded Goldbach confluence logic in `signals.py` becomes one strategy template in the template DSL. The DSL engine generalizes the scoring and signal flow.

### Step 5: Goldbach model = first strategy template
The complete Goldbach trading model becomes a pre-built template in the model library. It's both your personal trading system AND a product showcase.

---

## Code Metrics (automated-goldbach as of 2026-02-23)

| Module | Lines | Tests | Coverage | Reuse % |
|---|---|---|---|---|
| `src/goldbach_time.py` | 329 | Yes | Good | 95% |
| `src/pd_arrays.py` | 478 | Yes | Good | 80% |
| `src/signals.py` | 325 | Yes | Good | 60% |
| `src/data_feed.py` | 55 | Yes | Good | 70% |
| `src/alerts.py` | 18 | No | Stub | 0% (rebuild for SaaS) |
| `src/synth_data.py` | 0 | No | Placeholder | 0% |
| `config/settings.yaml` | 108 | — | — | 50% |
| **Total reusable** | **~1,100 LOC** | | | **~75% average** |

The automated-goldbach codebase gives you roughly 1,100 lines of tested, working code that forms the nucleus of the product's primitives library. That's 6 of 30 primitives already built, plus the scoring engine and data pipeline foundation.
