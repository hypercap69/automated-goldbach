# Machine Learning Strategy

## Guiding Principle

**The core product is rule-based and transparent. ML enhances — it never replaces — the SMC primitives engine.**

Every trading signal must be explainable: which concepts triggered it, why, and how much each one contributed. ML is used to improve accuracy, adapt parameters, and optimise execution — but the strategic decision ("should I trade this setup?") always traces back to interpretable SMC primitives.

Black-box models that traders can't interrogate will destroy trust with the ICT/SMC community. Transparency is the product. ML is the accelerant.

---

## Architecture: Four Layers

```
┌─────────────────────────────────────────────────────────┐
│  Layer 1: Rule-Based SMC Primitives                      │
│  Deterministic, transparent, fully explainable           │
│  FVG, OB, BOS, CHoCH, Kill Zones, Sweeps, etc.          │
│                                                          │
│  → "This is a bullish OB with 18pt displacement          │
│     in discount during NY AM kill zone"                  │
├─────────────────────────────────────────────────────────┤
│  Layer 2: Statistical Validation & Concept Attribution   │
│  Hypothesis testing, confidence intervals, attribution   │
│                                                          │
│  → "OBs with displacement >15pts hold 67% of the time.  │
│     Kill zone filter adds +9% to win rate."              │
├─────────────────────────────────────────────────────────┤
│  Layer 3: ML Enhancements (Interpretable)                │
│  HMM, Bayesian optimisation, classification, clustering  │
│                                                          │
│  → "Market is in trending regime (HMM). OB threshold     │
│     optimised to 17pts for current conditions."          │
├─────────────────────────────────────────────────────────┤
│  Layer 4: Execution Optimisation (Optional, Pro Tier)    │
│  Reinforcement learning for entry timing & sizing        │
│                                                          │
│  → "Valid setup confirmed. RL agent recommends entry     │
│     at CE of FVG. Position size: 2 contracts."           │
└─────────────────────────────────────────────────────────┘
```

**Users see and control Layers 1-2.** Layer 3 improves accuracy with interpretable models. Layer 4 is an optional enhancement that only touches execution, never the strategic decision.

---

## Layer 1: Rule-Based SMC Primitives (No ML)

This is the foundation. Pure deterministic detection logic.

- **No ML involved.** Every primitive is a pure function: `(OHLC data, params) → detections`
- Fully transparent, fully testable, fully auditable
- Defined in `SMC_PRIMITIVES.md` — 30+ primitives across 5 domains
- This layer alone is the MVP product

**Why no ML here:** The ICT/SMC community wants to understand their edge. If the detection logic is a neural network, the product promise ("we'll tell you which concepts work") is broken. Rule-based detection is a feature, not a limitation.

---

## Layer 2: Statistical Validation & Concept Attribution (No ML)

Classical statistics, not machine learning.

### Techniques Used

| Technique | Application |
|---|---|
| **Frequency analysis** | Hit rates per primitive (% of times price respects an OB, fills an FVG, etc.) |
| **Conditional probability** | P(trade wins \| OB + Kill Zone) vs P(trade wins \| OB alone) |
| **Permutation testing** | Shuffle trade labels to test if observed win rate is statistically significant vs random |
| **Confidence intervals** | "FVG fill rate is 73% ± 4% (95% CI)" — not just a point estimate |
| **Ablation analysis** | Systematically remove each primitive and measure impact on strategy performance |
| **Marginal contribution** | "Adding the kill zone filter improves Sharpe from 1.2 to 1.5" |

### Why Not ML Here

Concept attribution requires **decomposability** — you need to isolate the contribution of each primitive independently. ML models blend features together. Statistical testing keeps them separate.

### Output Example

```
Concept Attribution Report — 2022 Model on NQ (6 months)

Primitive                  | Win Rate Impact | Sharpe Impact | Verdict
---------------------------|-----------------|---------------|--------
H4 BOS (directional bias)  | +14%            | +0.4          | STRONG
H1 OB (point of interest)  | +11%            | +0.3          | STRONG
M5 CHoCH (LTF confirm)     | +7%             | +0.2          | MODERATE
NY AM Kill Zone (time)      | +9%             | +0.3          | STRONG
Premium/Discount (zone)     | +5%             | +0.1          | MODERATE
SSL Sweep (liquidity)       | +3%             | +0.1          | WEAK
OTE Zone (entry refinement) | +2%             | +0.05         | MARGINAL
```

This is the killer feature. No ML needed — just rigorous statistics.

---

## Layer 3: ML Enhancements (Interpretable Models)

These models improve the system's accuracy and adaptability while remaining interpretable. Each model has a clear input, output, and explanation.

### 3.1 Hidden Markov Models (HMM) — Regime Detection

**Purpose:** Detect what "state" the market is in (trending, ranging, volatile, quiet) and adjust strategy behaviour accordingly.

**Why HMM:**
- Probabilistic and interpretable — outputs state probabilities, not black-box scores
- Lightweight — runs on a single CPU, no GPU needed
- Well-suited to sequential data with hidden states (which is exactly what market regimes are)
- Already planned in `HIDDEN_MARKOV_MODELS.md` for algo path detection

**Implementation:**

| Component | Detail |
|---|---|
| Observable features | ATR (volatility), BOS frequency (trending), range width (ranging), volume |
| Hidden states | 3-5 states: Trending-Up, Trending-Down, Ranging, Volatile, Quiet |
| Training | Baum-Welch algorithm on 6-12 months of historical data |
| Inference | Viterbi algorithm to determine most likely current state |
| Output | `RegimeState(state=TRENDING_UP, probability=0.82, duration_bars=47)` |
| Library | `hmmlearn` (Python, lightweight, well-maintained) |

**How it's used:**
- Strategy templates can include a regime filter: "only trade this model in trending regimes"
- Concept attribution can be split by regime: "OBs hold 74% in trending markets but only 51% in ranging"
- Users see the regime classification and can override it

**Interpretability:** Full. Users see "the model classifies the current market as trending with 82% confidence based on ATR expansion and BOS frequency." No black box.

### 3.2 Bayesian Optimisation — Parameter Tuning

**Purpose:** Find optimal parameter values for SMC primitives (FVG minimum gap size, OB displacement threshold, kill zone windows, etc.) without brute-force grid search.

**Why Bayesian:**
- Sample-efficient — finds good parameters in 50-100 evaluations, not 10,000
- Handles noisy objective functions (backtest results are inherently noisy)
- Produces a posterior distribution over parameter values, not just a point estimate
- Shows parameter sensitivity (how much does performance change if the threshold shifts by ±2 points?)

**Implementation:**

| Component | Detail |
|---|---|
| Objective function | Strategy Sharpe ratio (or profit factor) from backtest |
| Parameters to optimise | FVG min gap, OB displacement threshold, kill zone windows, swing confirmation bars, etc. |
| Constraints | Parameters must stay within ICT-sensible ranges (no 1-point FVGs, no 100-point displacement) |
| Output | Optimal parameter set + sensitivity analysis |
| Library | `optuna` or `scikit-optimize` (Python) |

**How it's used:**
- User builds a strategy template with default parameters
- Platform runs Bayesian optimisation to find the best parameters for their chosen instrument and timeframe
- User sees the optimised parameters AND the sensitivity chart: "displacement threshold is optimal at 17pts, but performance is stable between 14-21pts"

**Interpretability:** Full. The parameters are the same ones the user already understands (FVG gap size, etc.). Bayesian optimisation just finds better values faster.

### 3.3 Classification Models — Setup Quality Scoring

**Purpose:** Given a detected setup (e.g., OB + CHoCH + Kill Zone), predict the probability of success based on contextual features.

**Why classification (Random Forest / XGBoost):**
- Feature importance is built-in — the model tells you which features matter most
- Handles mixed feature types (continuous: displacement size, categorical: session, ordinal: signal strength)
- Fast training and inference
- Well-understood, battle-tested

**Implementation:**

| Component | Detail |
|---|---|
| Features | Displacement size, number of confluent primitives, regime state, time of day, ATR, distance from HTF level, prior session range |
| Target | Binary: did the trade hit target (1) or stop (0) |
| Training | Walk-forward: train on months 1-6, validate on 7-8, test on 9-12 |
| Output | `SetupScore(probability=0.71, top_features=[displacement_size, regime, confluence_count])` |
| Library | `scikit-learn` or `xgboost` |

**How it's used:**
- After the rule engine detects a valid setup, the classifier scores it
- User sees: "This setup has a 71% estimated win probability. Top factors: strong displacement (23pts), trending regime, 4 confluent primitives"
- User decides whether to take it — the model advises, it doesn't decide

**Interpretability:** High. Feature importance is exposed. The user sees which factors the model weighted most heavily for THIS specific setup (using SHAP values if needed).

### 3.4 Clustering — Pattern Discovery

**Purpose:** Find recurring patterns in historical setups that the rule engine might not capture — emergent patterns from the data itself.

**Why clustering (DBSCAN / K-Means):**
- Unsupervised — discovers patterns without being told what to look for
- Can reveal "types" of setups that perform differently (e.g., "OBs formed during London session with high ATR" vs "OBs formed during Asian session with low ATR")
- Useful for building new primitives — if clustering reveals a consistent pattern, it can be formalised into a new rule

**Implementation:**

| Component | Detail |
|---|---|
| Features | Setup characteristics: time, displacement, ATR, regime, primitive types, outcome |
| Method | DBSCAN (density-based, handles noise, doesn't require pre-specifying cluster count) |
| Output | Cluster labels + cluster profiles: "Cluster 3: high-displacement OBs during London KZ in trending regimes — 78% win rate" |
| Library | `scikit-learn` |

**How it's used:**
- Run periodically on historical setup data
- Surface interesting clusters to users: "We found a pattern: OBs with >20pt displacement formed in the first 30 minutes of London session have a 78% hit rate — significantly higher than the 67% average"
- If a cluster is robust, formalise it as a new primitive or filter

**Interpretability:** Moderate. Cluster profiles are interpretable. The clustering algorithm itself is a black box, but the output (cluster descriptions) is transparent.

---

## Layer 4: Reinforcement Learning (Optional, Pro Tier Only)

### Scope: Execution Only

RL is **never** used for the strategic decision ("should I trade this setup?"). That decision is always made by Layers 1-3. RL is used **only** for:

1. **Entry timing** — within a valid setup window, when exactly to enter
2. **Position sizing** — given a valid signal, how many contracts
3. **Exit management** — trail stop, partial take-profit, hold for extension

### Why RL works here (and only here)

| Characteristic | Strategic decision | Execution decision |
|---|---|---|
| Needs transparency | Yes — user must understand WHY | Less critical — user already knows WHY, RL optimises HOW |
| Action space | Large (infinite combinations of primitives) | Small (enter now / wait / skip, 1-5 contracts) |
| Reward signal | Complex (concept attribution, multi-factor) | Simple (PnL of the trade) |
| Data requirements | Moderate (hundreds of setups) | Can learn from each bar within a setup window |
| User trust requirement | Very high | Moderate — user already trusts the setup |

### Implementation

| Component | Detail |
|---|---|
| Algorithm | PPO (Proximal Policy Optimisation) — stable, well-tested for continuous action spaces |
| State | Current price, distance from entry level, time remaining in setup window, ATR, spread, position status |
| Actions | Enter / Wait / Skip (entry timing), Contract count (sizing), Move stop / Take profit / Hold (exit management) |
| Reward | Risk-adjusted PnL per trade (Sharpe-weighted) |
| Training | Simulated execution on historical setups identified by Layers 1-3 |
| Constraints | Max position size, max loss per trade, must enter within setup validity window |
| Library | `stable-baselines3` (Python, GPU optional) |

### Safeguards

| Safeguard | Why |
|---|---|
| RL agent can only act WITHIN a validated setup | It can't invent trades — it can only optimise execution of trades the rule engine approved |
| Hard position limits | RL can't exceed user-defined max position size |
| Kill switch | User can disable RL and fall back to simple execution (enter at CE, fixed position size) |
| Performance monitoring | If RL execution underperforms simple execution over N trades, auto-disable and alert |
| Full logging | Every RL decision is logged with state, action, and reasoning for audit |

### User Experience

```
Rule engine: "Valid bullish OB setup detected in NY AM kill zone.
              Signal strength: STRONG. Concept attribution: 4 confluent primitives."

Without RL (Explorer/Builder tier):
    → Enter at CE of FVG, 1 contract, stop below OB, target at BSL

With RL (Pro tier):
    → RL agent: "Waiting 2 bars for better entry... Entering now at CE - 1.5pts.
                 2 contracts (volatility-adjusted). Trailing stop activated."
```

The user sees both recommendations. They choose which to follow. The RL agent is an advisor, not an autonomous trader (unless the user explicitly enables auto-execution).

---

## What We Explicitly Do NOT Use ML For

| Task | Why not ML |
|---|---|
| **Primitive detection** (FVG, OB, BOS, etc.) | These have clear mathematical definitions. ML would add complexity without adding value, and would destroy transparency. |
| **Concept attribution** | Requires decomposability — statistical testing is the right tool, not ML. |
| **Strategy template composition** | The ICT framework provides structural constraints. The combination engine uses rule-based constraint validation, not learned policies. |
| **Predicting market direction** | This is not a market prediction tool. It detects structures and validates them statistically. We don't claim to predict the future. |

---

## Library Summary

| Library | Layer | Purpose | GPU Required |
|---|---|---|---|
| `hmmlearn` | 3 | Hidden Markov Models — regime detection | No |
| `optuna` or `scikit-optimize` | 3 | Bayesian optimisation — parameter tuning | No |
| `scikit-learn` | 3 | Classification (Random Forest), clustering (DBSCAN) | No |
| `xgboost` | 3 | Classification (optional upgrade from sklearn) | No |
| `shap` | 3 | Explainability for classification models | No |
| `stable-baselines3` | 4 | Reinforcement learning — PPO agent | Optional (faster with GPU) |
| `gymnasium` | 4 | RL environment definition | No |

Total new dependencies for Layer 3: 3-4 lightweight Python packages.
Layer 4 adds 2 more, but only for Pro tier.

---

## Build Sequence

| Phase | ML Work | Depends On |
|---|---|---|
| Phase 1 (MVP — Attribution Report) | **None.** Pure Layer 1 + Layer 2. | Primitives + backtest harness |
| Phase 2 (Goldbach Validation) | HMM for algo path detection (Layer 3.1) | Historical data + backtest harness |
| Phase 3 (Web Platform) | Bayesian parameter optimisation (Layer 3.2) | Strategy template DSL + backtest API |
| Phase 3+ | Setup quality scoring (Layer 3.3) | Sufficient historical setup data from backtests |
| Phase 3+ | Pattern discovery (Layer 3.4) | Same as above |
| Phase 4 (Execution) | RL execution agent (Layer 4) | Live/paper execution bridge working |

**Layer 3 is Phase 2-3 work. Layer 4 is Phase 4+ work. The MVP ships with zero ML.**

---

## The Positioning Statement

> "Our core engine is rule-based and fully transparent — you see exactly which SMC concepts drove every signal and how each one contributes to your edge. For advanced users, interpretable ML models enhance regime detection, parameter optimisation, and setup scoring — always explainable, never a black box. Pro tier users can optionally enable AI-assisted execution timing within validated setups. The strategy logic stays yours. The AI helps you execute it better."
