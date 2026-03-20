# Codification Analysis — Easy to Hard Spectrum

The core challenge of this product is turning ICT's narrative-based, visually-taught concepts into deterministic, testable code. This document categorizes every concept by codification difficulty and explains what makes each one hard.

## The Fundamental Problem

ICT teaches by showing charts and narrating what happened. He says things like:
- "See how price aggressively displaced through that level?"
- "The algorithm is delivering price to that FVG"
- "Smart money is accumulating here"

These are **post-hoc narratives**. To codify them, you need to answer: **what, precisely, in the data would have told you this was happening at the time?**

That's the intellectual work of this project — turning narrative into mechanics.

---

## Tier 1: Straightforward (Clear Mathematical Definition)

These concepts have unambiguous price-action math. You can write the detection function from the definition alone.

| Concept | Why It's Easy | Key Decision |
|---|---|---|
| **Fair Value Gap** | 3-candle pattern: `candle_1.high < candle_3.low` (bullish). Binary yes/no. | Minimum gap size threshold (how many points/ticks counts as "significant"?) |
| **Premium/Discount** | Above or below 50% of HTF range. Pure arithmetic. | Which swing high/low defines the range? (lookback period) |
| **Consequent Encroachment** | Midpoint of any PD array. `(high + low) / 2`. | None — it's a derived value |
| **Kill Zones** | Fixed time windows. `if current_time in [start, end]`. | Which era of ICT's teaching to use (times vary 2016 vs 2022 vs 2024) |
| **OTE Zone** | 62-79% Fibonacci retracement of a move leg. Standard fib math. | How to define the "leg" (swing-to-swing? displacement start to end?) |
| **Equal Highs/Lows** | Cluster detection: multiple swing points within N ticks. | Tolerance parameter (how close is "equal"?) |
| **Rejection Block** | Candle with wick ≥ X% of total range. Single candle scan. | Wick percentage threshold, minimum candle range |
| **ICT Macros** | Fixed :50/:10 micro-windows. Same as kill zones. | None — times are defined |
| **Silver Bullet Windows** | Fixed 1-hour windows. FVG formed inside = valid. | Whether to require FVG specifically, or any PD array |
| **Goldbach Time Filter** | Prime-derived math on hour+minute values. Already implemented. | Already resolved in automated-goldbach |

**Estimated effort**: 1-2 days each. Most are <100 lines of code.

---

## Tier 2: Medium (Requires Contextual State)

These concepts are well-defined in principle but require tracking state across multiple bars or timeframes. The definitions themselves have ambiguity that requires opinionated parameter choices.

| Concept | Why It's Medium | Key Ambiguity |
|---|---|---|
| **Swing High/Low** | Need to define how many confirmation bars on each side. Different values = different structure. | `N` in "N-bar confirmed swing." ICT never gives a number — he eyeballs it. N=3? N=5? Depends on timeframe. |
| **Order Block** | Need to detect displacement AFTER the OB candle. Requires: (1) identify opposing candle, (2) verify displacement follows. | How much displacement qualifies? ICT says "aggressive" — need a number. 10 points? 20? Relative to ATR? |
| **Break of Structure** | Need to track a sequence of swings to know the current trend direction, then detect a break in that direction. | How many swings establish a "trend"? Does the break need a body close beyond the level, or just a wick? |
| **Change of Character** | Same as BOS but in opposing direction. Requires knowing current trend state. | Same ambiguities as BOS + how to handle "messy" structure where trend is unclear |
| **Market Structure Shift** | CHoCH + displacement. Two conditions ANDed together. | Displacement threshold (same as OB question). Does displacement need to be the CHoCH candle itself, or can it be the next few candles? |
| **Breaker Block** | Requires OB lifecycle tracking: OB forms → OB is mitigated → OB flips to breaker. Multi-stage detection. | When exactly does an OB become a breaker? Immediately on mitigation? Or only when price returns to it from the other side? |
| **Liquidity Sweep** | Price exceeds a level, then reverses. Need to define: how far = "exceeded," how fast = "reversal." | `max_dwell_bars` — if price stays beyond the level for 10 bars, is it still a sweep or a breakout? This is the hardest parameter. |
| **Turtle Soup** | A sweep with very fast reversal. Subset of liquidity sweep with tighter timing. | Speed threshold. 1 bar? 3 bars? Does the reversal need to reclaim the level, or just show rejection? |
| **BSL/SSL Detection** | Cluster detection at swing extremes. Need swing detection first (Tier 2 dependency). | Same swing definition ambiguity cascades here |
| **Displacement** | Large-body candle indicating institutional conviction. Pure price-action, but threshold is subjective. | Points? ATR multiple? Body-to-range ratio? ICT says "you'll know it when you see it" — not helpful for code. |
| **Liquidity Void** | Single large candle = imbalance. Simpler than FVG (no 3-candle pattern). | Size threshold. Same as displacement threshold? Or different? |
| **IPDA Data Ranges** | Look back 20/40/60 days for unmitigated PD arrays. Requires PD array lifecycle tracking over extended periods. | Do you count calendar days or trading days? How to handle weekend gaps? |
| **Propulsion Block** | FVG ∩ OB overlap zone. Requires both FVG and OB detection to already work. | What counts as "overlap"? Any overlap, or must the FVG be contained within the OB? |
| **Mitigation Tracking** | When does a PD array become "used up"? Price touching the edge? Closing through the midpoint? Closing through entirely? | ICT is inconsistent on this. Sometimes he says wick touch = mitigated, sometimes body close = mitigated. Must pick one (or make configurable). |

**Estimated effort**: 3-7 days each. 100-300 lines of code. Testing is the hard part — need golden baselines with annotated chart data.

---

## Tier 3: Hard (Narrative Concepts Requiring Creative Formalization)

These concepts are taught narratively by ICT. He identifies them **in retrospect** on historical charts. Turning them into forward-looking, real-time detectable signals requires creative mechanical definitions that approximate his visual pattern recognition.

| Concept | Why It's Hard | Approach to Codify |
|---|---|---|
| **Power of 3 / AMD** | ICT labels phases after the fact: "this was accumulation, this was manipulation, this was distribution." In real-time, you don't know which phase you're in. | **Mechanical proxy**: Detect consolidation range (Bollinger Band squeeze or ATR contraction). Manipulation = break of range boundary that reverses within N bars. Distribution = sustained move in the opposite direction. Must accept false positives. |
| **Judas Swing** | "The fake move at session open." Only identifiable after the real move starts. During the Judas move, it looks exactly like a real breakout. | **Mechanical proxy**: Session open → price moves to sweep prior session's high/low within first N minutes → reverses. Parameterize as: `sweep_window_minutes`, `reversal_confirmation_method`. Will have false positives where the "Judas" move was the real move. |
| **"The Algorithm"** | ICT's macro theory that an algorithm delivers price between liquidity pools and PD arrays in a deterministic sequence. He traces the "algorithm's path" after the fact. | **Mechanical proxy**: This IS the algo path model from automated-goldbach — track sequences of swing-to-swing moves and detect recurring patterns. HMM (Hidden Markov Model) is the right tool. Not a single function — it's a learned model over historical data. |
| **Institutional Order Flow** | ICT reads "intent" from candle behavior — "smart money is loading here." This is interpretive, not mechanical. | **Partial proxy**: Large-body candles at key levels (OB, FVG) suggest institutional activity. Volume profile at PD arrays (if volume data available). But true "intent reading" may not be codifiable — and that's an honest finding. |
| **Seasonal Tendencies** | ICT references quarterly, monthly, and weekly cycles — "Q1 NQ tends to expand to the upside." Statistical tendency, not a rule. | **Data-driven approach**: Backtest seasonal patterns statistically. Don't codify as a rule — codify as a **filter with a probability weight**. "Q1 bullish bias adds +3% to bullish signal scores." |
| **Weekly Profile Model** | ICT teaches that the week has a structure: Monday establishes range, Tuesday/Wednesday expand, Thursday reverses or continues, Friday retraces. | **Mechanical proxy**: Detect day-of-week biases statistically per instrument. But it's a probability distribution, not a detection function. Implement as a filter weight, not a primitive. |
| **Narrative/Context** | ICT often says "the story of the chart tells you..." — integrating multiple signals into a cohesive thesis. This is human judgment. | **Cannot fully codify.** The strategy template DSL is the closest approximation — it composes primitives into narratives. But the "reading" of the overall chart context is what separates ICT's discretionary calls from any mechanical system. This is the honest limitation of the product. |

**Estimated effort**: 2-4 weeks each. Some (like AMD, Judas Swing) are feasible with careful parameterization. Others (like "narrative/context") are honest limitations of mechanical systems — and saying so builds credibility.

---

## Codification Strategy

### Principle: Codify the mechanics, not the mystique.

ICT wraps actionable price-action mechanics in narrative and mystique. Strip the narrative, keep the mechanics.

| ICT teaches | The codifiable mechanic | Testable? |
|---|---|---|
| "The algorithm delivers price to the FVG" | Price has a statistical tendency to retrace into imbalances | Yes — FVG fill rate is measurable |
| "Smart money hunts stops" | Liquidity pools above/below clusters get swept before reversals | Yes — sweep-then-reverse rate is measurable |
| "Displacement shows institutional intent" | Large-body candles predict continuation | Yes — candle body > X points followed by continuation in N bars |
| "Time and price are married" | Certain time windows have higher volatility and directional bias | Yes — kill zone vs non-KZ win rates |
| "IPDA looks back 20/40/60 days" | 20/40/60-day lookback for unfilled PD arrays correlates with S/R | Yes — compare hit rates of IPDA levels vs random S/R |
| "The market is in accumulation" | Range-bound price action with declining volatility | Partially — ATR contraction is measurable, but "accumulation" vs "just ranging" is ambiguous |
| "Smart money is loading orders in this OB" | Multiple touches of an OB without mitigation + increasing volume | Partially — requires volume data, and "loading" is interpretive |

### Approach per tier:
1. **Tier 1**: Implement first. Quick wins, high confidence. Builds the foundation.
2. **Tier 2**: Implement with configurable parameters. Default to conservative thresholds. Let backtesting optimize.
3. **Tier 3**: Implement mechanical proxies where possible. Be transparent about limitations. Use as weighted filters, not hard signals. Let users know "this is our best approximation of [concept] — here's how it performs statistically."

### The Honest Limitations Statement

Part of the product's credibility is being transparent:

> "We've codified 25 out of 30+ ICT concepts into testable, backtestable detection modules. For concepts like Power of 3, Judas Swing, and seasonal tendencies, we use mechanical proxies that approximate the pattern — they won't catch every instance ICT would identify, but they capture the statistical tendency. For concepts like 'reading the narrative' and 'institutional intent,' we believe these resist mechanical codification and are best left to human discretion. Our tool handles the 80% that can be automated, so you can focus your attention on the 20% that requires judgment."

This positions the product as **honest and sophisticated**, not as a magic box.
