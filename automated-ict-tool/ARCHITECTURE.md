# System Architecture

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend (Web UI)                     │
│   Strategy Builder │ Backtest Viewer │ Attribution Dashboard │
└───────────────────────────┬─────────────────────────────────┘
                            │ REST / WebSocket
┌───────────────────────────┴─────────────────────────────────┐
│                        API Gateway                           │
│              Auth │ Rate Limiting │ Subscription Tier         │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────┴─────────────────────────────────┐
│                     Core Engine (Python)                      │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │  Primitives   │  │ Combination  │  │   Validation &    │  │
│  │   Library     │  │   Engine     │  │   Attribution     │  │
│  │              │  │              │  │                   │  │
│  │ • Structure  │  │ • Template   │  │ • Backtester      │  │
│  │ • PD Arrays  │──│   DSL        │──│ • Walk-Forward    │  │
│  │ • Liquidity  │  │ • Constraint │  │ • Monte Carlo     │  │
│  │ • Time       │  │   Validator  │  │ • Concept         │  │
│  │ • Price Zone │  │ • Enumerator │  │   Attribution     │  │
│  └──────────────┘  └──────────────┘  └───────────────────┘  │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │   Data        │  │  Execution   │  │   Export          │  │
│  │   Pipeline    │  │  Bridge      │  │   Engine          │  │
│  │              │  │              │  │                   │  │
│  │ • Ingestion  │  │ • Tradovate  │  │ • Pine Script     │  │
│  │ • Storage    │  │ • IBKR       │  │ • NinjaScript     │  │
│  │ • Alignment  │  │ • Paper Sim  │  │ • MQL5            │  │
│  │ • Streaming  │  │ • Risk Mgmt  │  │ • Python SDK      │  │
│  └──────────────┘  └──────────────┘  └───────────────────┘  │
│                                                              │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────┴─────────────────────────────────┐
│                     Data Layer                                │
│   TimescaleDB (OHLC) │ Redis (Cache) │ PostgreSQL (Users)    │
└─────────────────────────────────────────────────────────────┘
```

## Layer Details

### Layer 1: Primitives Library

**Purpose**: Detect individual SMC concepts from raw OHLC data.

**Design Principles**:
- Each primitive is a **pure function**: `(DataFrame, params) → list[Detection]`
- No side effects, no state, no I/O — deterministic and testable
- Every detection includes a `confidence` score (0.0-1.0) based on how cleanly the pattern matches
- Every detection includes the exact candles/bars that formed it (for visualization and audit)

**Module Structure**:
```
primitives/
├── __init__.py
├── base.py                 # Detection base class, PrimitiveResult
├── structure/
│   ├── swing.py            # SwingHigh, SwingLow
│   ├── bos.py              # Break of Structure
│   ├── choch.py            # Change of Character
│   ├── mss.py              # Market Structure Shift
│   └── multi_tf.py         # Internal vs External structure alignment
├── pd_arrays/
│   ├── fvg.py              # Fair Value Gap
│   ├── order_block.py      # Order Block
│   ├── breaker.py          # Breaker Block
│   ├── mitigation.py       # Mitigation Block (unmitigated OB tracking)
│   ├── rejection.py        # Rejection Block
│   ├── propulsion.py       # Propulsion Block (FVG ∩ OB)
│   ├── void.py             # Liquidity Void
│   └── goldbach_swing.py   # Goldbach Swing (proprietary)
├── liquidity/
│   ├── levels.py           # BSL, SSL, EQH, EQL detection
│   ├── sweep.py            # Liquidity Sweep
│   ├── turtle_soup.py      # Turtle Soup (fast reversal after sweep)
│   └── judas.py            # Judas Swing (session open fake move)
├── time/
│   ├── kill_zones.py       # Session windows
│   ├── macros.py           # ICT Macro :50/:10 windows
│   ├── silver_bullet.py    # Silver Bullet windows
│   ├── goldbach.py         # Goldbach time filter (proprietary)
│   ├── amd.py              # Power of 3 / AMD cycle detection
│   └── ipda.py             # IPDA 20/40/60 day lookback ranges
└── price_zones/
    ├── premium_discount.py # Premium/Discount zone
    ├── ote.py              # Optimal Trade Entry zone
    ├── ce.py               # Consequent Encroachment (midpoints)
    └── fiddy_band.py       # 40-60% retracement band (proprietary)
```

### Layer 2: Combination Engine

**Purpose**: Compose primitives into complete trading strategies.

**Strategy Template DSL**:
```python
class StrategyTemplate:
    name: str
    description: str

    # Required components
    htf_bias: BiasRule          # How to determine direction
    point_of_interest: POIRule  # Where to look for entries
    entry_trigger: EntryRule    # When to enter
    stop_loss: StopRule         # Where to place stop
    take_profit: TargetRule     # Where to take profit

    # Optional filters
    time_filter: TimeRule | None
    liquidity_filter: LiquidityRule | None
    price_zone_filter: PriceZoneRule | None

    # Constraints (enforced by the engine)
    required_alignment: list[AlignmentConstraint]
```

**Constraint Validator**:
- Rejects nonsensical combinations (buying in premium, selling in discount without override)
- Ensures structural hierarchy (HTF bias established before LTF entry)
- Validates temporal consistency (can't require two mutually exclusive sessions)

**Enumeration Engine** (for automated discovery):
- Takes a set of enabled primitives + constraints
- Generates all valid combinations within those constraints
- Much smaller search space than indicator-based genetic programming because ICT logic constraints eliminate most nonsensical combos
- Optional: genetic optimization of parameters within valid templates

### Layer 3: Validation & Attribution

**Backtester**:
- Event-driven architecture (not vectorized) — handles multi-timeframe correctly
- Realistic execution model:
  - Configurable slippage (ticks)
  - Commission per trade
  - No look-ahead bias (strict time ordering)
  - Partial fill modeling (optional)
  - Spread modeling (bid/ask, not just last price)
- Output: trade log with entry/exit/PnL per trade

**Robustness Suite**:
- Walk-forward optimization (train on window N, test on N+1, slide forward)
- Walk-forward matrix (multiple window sizes)
- Monte Carlo — trade order shuffling (equity curve stability)
- Monte Carlo — parameter perturbation (±10% on all thresholds, does it still work?)
- Out-of-sample hold-out (60/40 or 70/30 train/test split)
- Multi-instrument validation (does an NQ strategy work on ES? YM? GC?)

**Concept Attribution** (the killer feature):
- For each strategy, systematically enable/disable individual primitives
- Measure marginal contribution of each primitive to:
  - Win rate
  - Average R:R
  - Profit factor
  - Sharpe ratio
- Output: "FVG filter adds +12% win rate, kill zone filter adds +9%, OTE zone adds +4%, liquidity sweep filter adds +2%"
- This answers the question the entire ICT community debates: which concepts actually work?

### Layer 4: Data Pipeline

**Ingestion**:
- Historical: CSV upload (user-provided) or vendor API (Polygon.io, Databento, or similar)
- Live: WebSocket feed from broker (Tradovate, IBKR)
- Format: Standard OHLCV with microsecond timestamps

**Storage**:
- TimescaleDB (time-series optimized PostgreSQL) for OHLC data
- Hypertables partitioned by instrument + date
- Continuous aggregates for multi-timeframe bars (1m → 5m → 15m → 1H → 4H → D)
- Custom 27-minute bar alignment for Goldbach system

**Streaming**:
- Real-time bar formation from tick data
- WebSocket push to frontend for live chart updates
- Event emission on bar close (triggers primitive re-evaluation)

### Layer 5: Execution Bridge

**Paper Trading**:
- Internal simulator with configurable fill model
- Tracks position, P&L, drawdown in real-time
- Required before any live trading

**Live Execution**:
- Tradovate API (primary — NQ/MNQ futures)
- IBKR TWS API (secondary — broader instrument coverage)
- Risk guardrails:
  - Max position size
  - Max daily loss (hard stop)
  - Max trades per session
  - Kill switch (immediately flatten all positions)

### Layer 6: Export Engine

**TradingView Pine Script**:
- Generate Pine Script that implements the strategy
- Users can overlay on their charts
- Limited by Pine Script's capabilities (no multi-timeframe in real-time, etc.)

**NinjaScript**:
- For NinjaTrader users
- Full strategy export with entry/exit logic

**MQL5**:
- For MetaTrader 5 (forex-focused users)

**Python SDK**:
- For Pro tier users who want programmatic access
- `pip install smc-engine`
- Full access to primitives library and backtester

---

## Tech Stack

| Layer | Technology | Rationale |
|---|---|---|
| Frontend | React + TypeScript + Tailwind | Proven stack, fast iteration (same as automated-goldbach RAG UI) |
| API | FastAPI (Python) | Async, fast, auto-docs, same language as engine |
| Core Engine | Python 3.11+ | Pandas/NumPy for data, same as existing codebase |
| Time-series DB | TimescaleDB | Purpose-built for OHLC, SQL-compatible |
| Cache | Redis | Session cache, rate limiting, real-time pub/sub |
| User DB | PostgreSQL | Auth, subscriptions, strategy storage |
| Auth | Supabase Auth or Auth0 | Don't build auth from scratch |
| Payments | Stripe | Subscription billing |
| Deployment | AWS EKS or Railway | Start simple (Railway), scale to EKS when needed |
| CI/CD | GitHub Actions | Existing workflow from goldenpath-idp-infra |

---

## Data Flow: Backtest Request

```
User clicks "Run Backtest"
        │
        ▼
API receives strategy template + date range + instrument
        │
        ▼
Data Pipeline loads OHLC for date range from TimescaleDB
        │
        ▼
Multi-timeframe bar generator creates all needed timeframes
        │
        ▼
Event loop walks through bars chronologically:
  For each bar close:
    1. Run all enabled primitives (detect FVGs, OBs, BOS, etc.)
    2. Update primitive lifecycle state (mitigation, invalidation)
    3. Check combination rules (does current state match entry criteria?)
    4. If entry triggered → record trade with stop/target
    5. Check open trades for stop/target hit
    6. Emit events for concept attribution tracking
        │
        ▼
Post-processing:
  - Calculate performance metrics
  - Run robustness tests
  - Run concept attribution (re-run with each primitive disabled)
  - Generate report
        │
        ▼
Return results to frontend for visualization
```
