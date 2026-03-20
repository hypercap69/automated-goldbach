# MVP & Phased Roadmap

## Guiding Principle

Don't build the full platform. Validate demand first with the smallest useful thing, then expand.

---

## Phase 0: Data Foundation (Unblocks Everything)

**Duration**: 1-2 weeks
**Status**: BLOCKER — nothing else works without real data

### Tasks
- [ ] Source 6-12 months of NQ/MNQ 1-minute OHLC data
- [ ] Evaluate data vendors: Polygon.io, Databento, FirstRate Data, Kibot
- [ ] Build ingestion pipeline (CSV → standardized DataFrame)
- [ ] Build multi-timeframe bar generator (1m → 5m → 15m → 27m → 1H → 4H → D)
- [ ] Verify data quality: gaps, timezone alignment, holiday handling

### Decision: Data Vendor
| Vendor | Cost | Coverage | Quality | API |
|---|---|---|---|---|
| Polygon.io | $29-199/mo | Stocks + Futures | Good | REST + WebSocket |
| Databento | Usage-based | Futures focused | Excellent | REST + native |
| FirstRate Data | One-time purchase | Futures | Good | CSV download |
| Kibot | $50-200/yr | Futures | Decent | FTP download |

**Recommendation**: Start with FirstRate Data (one-time CSV purchase for historical). Move to Polygon.io or Databento for live data later.

### Deliverable
- `data/` directory with clean, validated NQ 1-minute OHLC (6+ months)
- `data_pipeline.py` that generates all needed timeframes deterministically

---

## Phase 1: Concept Attribution MVP (The Wedge Product)

**Duration**: 4-6 weeks
**Goal**: Answer the question every SMC trader has — "which concepts actually work?"

This is NOT the full platform. This is a **report product** — a monthly publication with statistical analysis of SMC concepts on real market data. Validates demand before building the strategy builder.

### Tasks
- [ ] Implement Tier 1 primitives (FVG, OB, RB, Premium/Discount, Kill Zones, OTE, CE, EQH/EQL)
- [ ] Implement swing detection (foundation for Tier 2)
- [ ] Implement BOS/CHoCH detection
- [ ] Implement BSL/SSL detection + liquidity sweep detection
- [ ] Build basic backtesting harness (event-driven, single instrument)
- [ ] Build concept attribution engine:
  - For each detected PD array: did price respect it? How far? How often?
  - For each time filter: does it improve outcomes vs no filter?
  - For each concept combination: what's the marginal contribution?
- [ ] Generate first attribution report on NQ (6 months of data)

### Deliverable
- **SMC Concept Attribution Report — NQ Futures** (PDF + interactive HTML)
- Content:
  - FVG fill rates by timeframe (1m, 5m, 15m, 1H, 4H)
  - OB hold rates by displacement size
  - Kill zone vs non-kill-zone performance
  - Premium/Discount filter effectiveness
  - BOS/CHoCH as directional filters — do they improve win rate?
  - Top 5 and bottom 5 concept combinations by profit factor
- Ship as: Gumroad/Lemon Squeezy digital product, $29-49 one-time
- Also post key findings as free Twitter/X content to build audience

### Success Criteria
- 100+ paid downloads in first month = strong validation
- 50+ = moderate validation, continue iterating
- <50 = pivot the positioning or dig deeper into community needs

---

## Phase 2: Personal Strategy Validation

**Duration**: 4-6 weeks (can overlap with Phase 1 distribution)
**Goal**: Complete the automated-goldbach backtesting and validate the Goldbach model

### Tasks
- [ ] Implement algo path state tracking (`src/algo_path.py`)
- [ ] Implement Turtle Soup classification at 29/35
- [ ] Build full backtest harness with execution model (slippage, commission)
- [ ] Run Goldbach model over 6-12 months of NQ data
- [ ] Calculate: Sharpe, max drawdown, profit factor, win rate by signal strength
- [ ] Walk-forward validation
- [ ] Parameter sensitivity analysis (does ±1 on Goldbach target break the system?)

### Deliverable
- Validated (or invalidated) Goldbach trading model with statistical evidence
- Decision: proceed to execution, or refine the model

### Why This Matters for the Product
- The Goldbach model becomes a **case study** for the platform
- "Here's a proprietary model we built and validated using our own tools"
- Proof that the platform works, using your own money on the line

---

## Phase 3: Strategy Builder Web App (The Platform)

**Duration**: 8-12 weeks
**Goal**: Build the actual SaaS product

### Tasks

**Backend**:
- [ ] FastAPI application with auth (Supabase Auth or Auth0)
- [ ] Strategy template API (CRUD for strategy definitions)
- [ ] Backtest job queue (Celery + Redis for async backtest execution)
- [ ] Results storage and retrieval (PostgreSQL)
- [ ] Subscription tier enforcement (Stripe integration)
- [ ] Concept attribution API endpoint

**Primitives Engine** (expanding from Phase 1):
- [ ] Complete all Tier 2 primitives (breaker blocks, mitigation tracking, Judas Swing, etc.)
- [ ] Multi-timeframe alignment engine
- [ ] Strategy template DSL (composable rules)
- [ ] Constraint validator (reject invalid combinations)

**Frontend**:
- [ ] Strategy builder UI (select primitives, compose templates)
- [ ] Backtest results dashboard (equity curve, trade list, metrics)
- [ ] Concept attribution visualization (bar charts showing each concept's contribution)
- [ ] Interactive chart with PD array overlays (show where detections occurred)
- [ ] Account management (subscription, billing)

**Robustness Suite**:
- [ ] Walk-forward optimization
- [ ] Monte Carlo (trade shuffling + parameter perturbation)
- [ ] Out-of-sample validation

### Deliverable
- Live web app at `smcengine.com` (or similar)
- Explorer tier ($49/mo) functional
- Builder tier ($99/mo) functional
- Pre-built model library: 2022 Model, Unicorn Model, Silver Bullet, Turtle Soup, AMD

---

## Phase 4: Execution & Export

**Duration**: 6-8 weeks
**Goal**: Let users trade their validated strategies

### Tasks
- [ ] Paper trading simulator (internal)
- [ ] TradingView Pine Script exporter
- [ ] Tradovate API execution bridge
- [ ] IBKR TWS API execution bridge
- [ ] Risk management guardrails (max position, max loss, kill switch)
- [ ] Real-time monitoring dashboard

### Deliverable
- Pro tier ($199/mo) functional
- Users can go from strategy builder → backtest → paper trade → live trade without leaving the platform

---

## Phase 5: Community & Data Flywheel

**Duration**: Ongoing
**Goal**: Build network effects

### Tasks
- [ ] Strategy sharing (anonymized — share backtest results without revealing exact rules)
- [ ] Community leaderboard (who has the best-performing SMC strategies?)
- [ ] Aggregate concept attribution (across all users' backtests, which concepts perform best?)
- [ ] Monthly "State of SMC" report (automated from aggregate data)
- [ ] Multi-instrument expansion (ES, YM, GC, CL, forex pairs)
- [ ] Tier 3 concept implementations (AMD, Judas Swing mechanical proxies)
- [ ] HMM-based algo path detection (from automated-goldbach research)

---

## Timeline Summary

| Phase | Duration | Investment | Revenue |
|---|---|---|---|
| Phase 0: Data | 1-2 weeks | $50-200 (data purchase) | — |
| Phase 1: Attribution Report | 4-6 weeks | Time only | $1,500-5,000 (digital product sales) |
| Phase 2: Goldbach Validation | 4-6 weeks | Time only | — (personal trading) |
| Phase 3: Web Platform | 8-12 weeks | $50-100/mo hosting | $2,500-10,000/mo (subscriptions) |
| Phase 4: Execution | 6-8 weeks | Same | +$5,000-15,000/mo (Pro tier) |
| Phase 5: Community | Ongoing | Scales with users | $50,000+/mo target |

**Total time to first revenue**: 6-8 weeks (Phase 0 + Phase 1)
**Total time to SaaS launch**: 6-8 months

---

## Critical Path

```
Phase 0 (DATA) ──► Phase 1 (ATTRIBUTION REPORT) ──► Phase 3 (PLATFORM)
                          │                                │
                          ▼                                ▼
                   Phase 2 (GOLDBACH)              Phase 4 (EXECUTION)
                                                          │
                                                          ▼
                                                   Phase 5 (COMMUNITY)
```

Phase 0 is the single biggest blocker. Without real data, nothing else moves forward.
Phase 1 and Phase 2 can run in parallel once data is sourced.
Phase 3 depends on Phase 1 (the primitives built for the report become the platform's engine).
