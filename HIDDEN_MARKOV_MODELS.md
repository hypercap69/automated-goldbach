# Hidden Markov Model Integration — Automated Goldbach

> **Source Reference:** https://www.youtube.com/watch?v=EUSXhJNwRqI&t=134s

---

## 1. Algo Path Detection (the biggest fit)

This is the #1 open problem in `STRATEGY_DETAILS.md` Section 8 and `QUANT_WORK.md` — *"which algo path is the market currently running?"* There's no code for it yet, and the planned `algo_path.py` module has no detection heuristic defined.

An HMM is literally built for this:

- **Hidden states**: Path 1 position (start/early/mid/late/end), Path 2 position (start/early/mid/late/end), No-path (noise)
- **Observations**: Which GB/CE time produced the last swing, the direction of that swing, the distance in points
- **Transitions**: Learned from historical data — how likely is the market to move from Path 1 mid to Path 1 late vs jump to Path 2 start?
- **Decoding**: Viterbi gives you the most likely path sequence at any point in the session

This directly replaces the vague "track the last 2-3 GB swings to infer the sequence" suggestion with a probabilistic model that can quantify confidence.

**Where it plugs in**: New `src/algo_path.py` -> feeds into `signals.py` as a filter. Signal generation currently has no algo path awareness — an HMM state output becomes the missing `position` field that determines if you're at a tradeable beginning/end transition or an ignorable mid-algo swing.

---

## 2. Session Phase / Market Regime Detection

The strategy defines 90-minute cycles (Accumulation -> Manipulation -> Distribution) but has no way to detect which phase is active beyond the clock. Price behavior differs across regimes, and the clock boundaries are approximate.

- **Hidden states**: Accumulation (range-bound, building positions), Manipulation (false breakout / liquidity grab), Distribution (trend move)
- **Observations**: Volatility (ATR of recent 27-min bars), volume profile, range expansion/contraction, number of PD arrays forming
- **Transitions**: A-M-D follows a roughly sequential pattern but the timing varies — an HMM captures this without rigid time gates

**Where it plugs in**: Feeds into risk management in `config/settings.yaml` — different `max_trades_per_session` or `min_strength` thresholds depending on detected phase. A Manipulation phase signal (turtle soup) has different characteristics than a Distribution phase signal (displacement).

---

## 3. Turtle Soup vs Displacement Classification

This is explicitly undefined in the codebase (listed as "Not started" in `QUANT_WORK.md` Phase 1). Currently there's no way to distinguish a false breakout from a continuation at the 29/35 levels.

- **Hidden states**: Turtle Soup (reversal incoming), Displacement (continuation incoming)
- **Observations**: Sequence of 1-min candle features after price hits a key level — wick ratios, body sizes, volume, how many candles close beyond the level, whether an FVG forms in the breakout direction
- **Transitions**: Prior state history matters — a turtle soup after a distribution phase move is different from one during accumulation

This is a short-sequence HMM (3-5 candle observations) rather than a session-length one. The Viterbi path at candle 3 tells you which classification is more probable, which directly determines trade direction.

**Where it plugs in**: New classification function called from `signals.py` after a 29/35 level interaction is detected. The current `TradingSignal` dataclass already has `direction` — this determines whether it's LONG or SHORT.

---

## 4. Signal Strength Refinement

The current strength scoring in `signals.py` is purely rule-based (count of confluences). An HMM can learn that certain sequences of market states leading into a signal produce PREMIUM outcomes while others produce WEAK ones.

- **Hidden states**: High-expectancy setup forming, Low-expectancy setup, No setup
- **Observations**: The last N signal features — which PD arrays are active, what time priority fired, what algo path position, what session phase
- **Emission probabilities**: Learned from backtested trade outcomes (win/loss/breakeven at each strength level)

**Where it plugs in**: Replaces or supplements the `SignalStrength` enum assignment in `signals.py`. Instead of rule-counting, the HMM posterior probability of being in "high-expectancy" state becomes the strength score.

---

## Practical Integration Architecture

```
src/
├── goldbach_time.py          # existing — time filter
├── pd_arrays.py              # existing — price structure
├── signals.py                # existing — enhanced with HMM outputs
├── data_feed.py              # existing — data loading
├── alerts.py                 # existing — notifications
├── hmm/                      # NEW
│   ├── __init__.py
│   ├── regime_model.py       # Session phase HMM (#2)
│   ├── path_model.py         # Algo path detection HMM (#1)
│   ├── reaction_model.py     # Turtle soup vs displacement HMM (#3)
│   └── training.py           # Baum-Welch fitting on historical data
```

**Dependencies**: `hmmlearn` (scikit-learn compatible, lightweight) or hand-roll with NumPy since the state spaces are small (5-11 states). No deep learning needed — these are small discrete HMMs.

---

## The Catch

Every one of these requires **real market data** to train on — which is the same Phase 0 blocker that already exists. You can define the state spaces and observation encodings now, but Baum-Welch needs those 3-6 months of NQ 1-min bars to learn meaningful transition and emission matrices. Synthetic data won't cut it for learning real market regime dynamics.

**Recommended order**:
1. Source real data (unblocks everything)
2. Build the algo path HMM first — it solves the biggest open gap and has the most clearly defined state space from the strategy docs
3. Add regime detection second — it improves risk management
4. Turtle soup classifier third — it resolves the last undefined trading rule
5. Signal strength refinement last — it's an optimization on top of working fundamentals
