# SMC Primitives Library — Full Specification

This document defines every Smart Money Concept primitive that the platform must detect, track, and compose into strategies. Each primitive is a discrete, testable detection module.

Primitives are grouped into five domains: **Market Structure**, **PD Arrays**, **Liquidity**, **Time**, and **Price Zones**.

---

## 1. Market Structure Primitives

These define the directional bias and structural context.

### 1.1 Swing High / Swing Low
- **Definition**: A local price extreme confirmed by N bars on each side
- **Parameters**: `confirmation_bars` (default: 3), `timeframe`
- **Output**: `SwingPoint(type=HIGH|LOW, price, timestamp, confirmed_at)`
- **Notes**: Foundation for all structure primitives. The definition of "swing" is ICT's biggest ambiguity — must be configurable per timeframe.

### 1.2 Break of Structure (BOS)
- **Definition**: Price closes beyond a prior swing point in the direction of the existing trend
- **Bullish BOS**: Price closes above a prior swing high (in an uptrend)
- **Bearish BOS**: Price closes below a prior swing low (in a downtrend)
- **Parameters**: `swing_lookback`, `require_body_close` (vs wick), `timeframe`
- **Output**: `BOS(direction=BULL|BEAR, broken_level, break_candle, prior_swing)`
- **Notes**: Confirms trend continuation. Must track trend state to distinguish BOS from CHoCH.

### 1.3 Change of Character (CHoCH)
- **Definition**: First break of structure in the **opposing** direction after a trend leg
- **Bullish CHoCH**: In a downtrend, price closes above a prior swing high
- **Bearish CHoCH**: In an uptrend, price closes below a prior swing low
- **Parameters**: Same as BOS + `min_trend_swings` (how many swings constitute a "trend" before CHoCH is valid)
- **Output**: `CHoCH(direction=BULL|BEAR, broken_level, break_candle, prior_trend_leg)`
- **Notes**: First signal of potential reversal. Not confirmation — needs follow-through.

### 1.4 Market Structure Shift (MSS)
- **Definition**: CHoCH accompanied by **displacement** (aggressive momentum candle)
- **Parameters**: CHoCH params + `displacement_threshold` (min candle body size in points)
- **Output**: `MSS(choch, displacement_candle, displacement_points)`
- **Notes**: Stronger reversal signal than CHoCH alone. The displacement is what separates "nibble" from "conviction."

### 1.5 Internal vs External Structure
- **Internal**: Swing points within a higher-timeframe leg (sub-structure)
- **External**: The higher-timeframe swing points themselves
- **Parameters**: `htf_timeframe`, `ltf_timeframe`
- **Output**: `StructureContext(external_trend, internal_trend, alignment=ALIGNED|DIVERGENT)`
- **Notes**: Multi-timeframe structure alignment is core to ICT. A bullish internal CHoCH inside a bearish external trend = potential trap.

---

## 2. PD Array Primitives

Premium/Discount arrays — institutional reference levels where price is expected to react.

### 2.1 Fair Value Gap (FVG)
- **Definition**: 3-candle pattern where candle 1's extreme doesn't overlap candle 3's extreme, creating an imbalance
- **Bullish FVG**: `candle_1.high < candle_3.low` (gap up)
- **Bearish FVG**: `candle_1.low > candle_3.high` (gap down)
- **Parameters**: `min_gap_points` (minimum gap size), `timeframe`
- **Output**: `FVG(type=BULL|BEAR, high, low, midpoint_CE, formation_time, status=OPEN|PARTIALLY_FILLED|MITIGATED)`
- **Lifecycle**: Open → Partially filled (price enters but doesn't close through) → Mitigated (price closes through)
- **Status**: IMPLEMENTED in `automated-goldbach/src/pd_arrays.py`

### 2.2 Order Block (OB)
- **Definition**: Last opposing candle before a displacement move
- **Bullish OB**: Last bearish candle before bullish displacement (demand zone)
- **Bearish OB**: Last bullish candle before bearish displacement (supply zone)
- **Parameters**: `displacement_threshold` (min move after OB, in points), `timeframe`
- **Output**: `OrderBlock(type=BULL|BEAR, high, low, midpoint_CE, formation_time, displacement_points, status=UNMITIGATED|MITIGATED)`
- **Lifecycle**: Unmitigated → Mitigated (price returns and closes through the OB body)
- **Status**: IMPLEMENTED in `automated-goldbach/src/pd_arrays.py`

### 2.3 Breaker Block
- **Definition**: An Order Block that **failed** (was mitigated/broken through) and now acts as a level on the opposite side
- **Bullish Breaker**: Former bearish OB that was broken to the upside — now acts as support
- **Bearish Breaker**: Former bullish OB that was broken to the downside — now acts as resistance
- **Parameters**: Inherits from OB + `require_retest` (does price need to come back to the breaker?)
- **Output**: `BreakerBlock(original_ob, break_candle, type=BULL|BEAR, high, low, status=UNTESTED|TESTED|FAILED)`
- **Notes**: Requires OB lifecycle tracking to detect. An OB must first exist, then be mitigated, then flip polarity.

### 2.4 Mitigation Block
- **Definition**: An unmitigated Order Block from a **prior** price leg that price has not yet returned to
- **Parameters**: `max_lookback_bars`, `timeframe`
- **Output**: Same as OrderBlock but with `age_bars` (how old the OB is)
- **Notes**: ICT emphasizes that "old" unmitigated OBs are high-probability. The IPDA data range concept (20/40/60 day lookback) applies here.

### 2.5 Rejection Block (RB)
- **Definition**: Candle with a long wick (≥50% of total range) indicating a failed auction
- **Bullish RB**: Long lower wick (buyers rejected lower prices)
- **Bearish RB**: Long upper wick (sellers rejected higher prices)
- **Parameters**: `min_wick_pct` (default: 50%), `min_range_points`, `timeframe`
- **Output**: `RejectionBlock(type=BULL|BEAR, wick_high, wick_low, body_high, body_low)`
- **Status**: IMPLEMENTED in `automated-goldbach/src/pd_arrays.py`

### 2.6 Propulsion Block
- **Definition**: An FVG **nested inside** an Order Block — the overlap zone
- **Parameters**: Inherits from FVG + OB
- **Output**: `PropulsionBlock(fvg, order_block, overlap_high, overlap_low)`
- **Notes**: Considered highest-probability PD array. This is the "Unicorn" model entry.

### 2.7 Liquidity Void
- **Definition**: A single large-body candle that represents an imbalance (no 3-candle pattern needed)
- **Parameters**: `min_body_points`, `timeframe`
- **Output**: `LiquidityVoid(type=BULL|BEAR, open, close, high, low)`
- **Notes**: Distinguished from FVG by being a single candle. Price often returns to fill the void.

### 2.8 Goldbach Swing (Proprietary)
- **Definition**: Swing high/low formed at a valid Goldbach or Consequent Encroachment time
- **Parameters**: Inherits from SwingHigh/SwingLow + Goldbach time filter
- **Output**: `GoldbachSwing(swing, goldbach_time, priority=P1|P2|P3|P4)`
- **Status**: IMPLEMENTED in `automated-goldbach/src/pd_arrays.py`
- **Notes**: Proprietary to our platform. Not part of standard ICT teaching.

---

## 3. Liquidity Primitives

These detect where resting orders (stops, limits) are likely clustered.

### 3.1 Buy-Side Liquidity (BSL)
- **Definition**: Resting sell stops above swing highs, equal highs, or obvious resistance
- **Detection**: Cluster of swing highs within N ticks of each other
- **Parameters**: `cluster_tolerance_ticks`, `min_touches` (how many highs form the level)
- **Output**: `BSL(price_level, touch_count, first_formed, last_touched)`

### 3.2 Sell-Side Liquidity (SSL)
- **Definition**: Resting buy stops below swing lows, equal lows, or obvious support
- **Detection**: Cluster of swing lows within N ticks of each other
- **Parameters**: Same as BSL
- **Output**: `SSL(price_level, touch_count, first_formed, last_touched)`

### 3.3 Equal Highs (EQH)
- **Definition**: Two or more swing highs at nearly identical price levels — "engineered" liquidity
- **Parameters**: `tolerance_ticks` (how close counts as "equal"), `min_count` (default: 2)
- **Output**: `EQH(price_level, swing_points[], count)`
- **Notes**: ICT teaches these are deliberately formed to attract breakout buyers whose stops then get hunted.

### 3.4 Equal Lows (EQL)
- **Definition**: Two or more swing lows at nearly identical price levels
- **Parameters**: Same as EQH
- **Output**: `EQL(price_level, swing_points[], count)`

### 3.5 Liquidity Sweep
- **Definition**: Price moves beyond a liquidity level and then reverses
- **Parameters**: `liquidity_level` (BSL or SSL), `min_penetration_ticks`, `max_dwell_bars` (how long price can stay beyond before it's a breakout, not a sweep), `reversal_confirmation` (close back inside, or wick rejection)
- **Output**: `LiquiditySweep(level_swept, sweep_candle, penetration_ticks, reversal_type=WICK|BODY_CLOSE)`
- **Notes**: Core ICT concept — "smart money" takes out retail stops before reversing. The `max_dwell_bars` parameter is crucial and heavily debated.

### 3.6 Turtle Soup
- **Definition**: A liquidity sweep that produces an immediate reversal — a false breakout
- **Parameters**: Inherits from LiquiditySweep + `max_reversal_bars` (how quickly must reversal happen)
- **Output**: `TurtleSoup(sweep, reversal_candle, reversal_speed_bars)`
- **Notes**: Named after the Linda Raschke pattern but ICT has his own interpretation. The speed of reversal is what distinguishes Turtle Soup from a regular sweep.

### 3.7 Judas Swing
- **Definition**: The initial move at a session open that goes in the **wrong** direction to grab liquidity before the real move
- **Parameters**: `session` (London, NY AM), `lookback_for_liquidity` (where was the nearest liquidity in the opposite direction?), `reversal_timeframe`
- **Output**: `JudasSwing(session, fake_direction, sweep_level, reversal_time, real_direction)`
- **Notes**: Hard to detect in real-time (only confirmable after reversal). Can be parameterized: "opening move that sweeps prior session's high/low then reverses within N minutes."

---

## 4. Time Primitives

ICT emphasizes that time is as important as price. These define when to trade.

### 4.1 Kill Zones
- **Definition**: High-probability trading windows aligned with institutional session times
- **Sessions** (all times in ET / New York):
  - **Asia**: 20:00 - 00:00
  - **London**: 02:00 - 05:00 (core), extended to 07:00
  - **NY AM**: 09:30 - 12:00 (core), often 08:30 for news
  - **NY PM**: 13:30 - 16:00
- **Parameters**: `session`, `use_extended` (core vs extended window)
- **Output**: `KillZone(session, start, end, is_active)`
- **Notes**: Times vary across ICT's teaching eras. Must be configurable.

### 4.2 ICT Macros
- **Definition**: Specific :50/:10 micro-windows where price often makes significant moves
- **Windows** (ET):
  - 09:50 - 10:10 (NY AM open macro)
  - 10:50 - 11:10 (NY AM mid-session macro)
  - 11:50 - 12:10 (NY AM close / lunch macro)
  - 13:10 - 13:40 (NY PM open macro — sometimes referenced)
  - 15:15 - 15:45 (NY PM close macro — less commonly taught)
  - 02:33 - 03:00 (London open macro)
  - 04:03 - 04:30 (London continuation macro)
- **Parameters**: `macro_window`, `tolerance_minutes`
- **Output**: `ICTMacro(window_name, start, end, is_active)`

### 4.3 Silver Bullet
- **Definition**: Specific 1-hour windows where FVGs formed during these times have higher probability
- **Windows** (ET):
  - 03:00 - 04:00 (London Silver Bullet)
  - 10:00 - 11:00 (NY AM Silver Bullet)
  - 14:00 - 15:00 (NY PM Silver Bullet)
- **Entry model**: FVG formed during Silver Bullet window → wait for price to return to CE of FVG → enter
- **Parameters**: `window`, `require_fvg_during_window`
- **Output**: `SilverBullet(window, fvg_formed, entry_level_CE)`

### 4.4 Goldbach Time Filter (Proprietary)
- **Definition**: Prime-number-derived time zones based on the Goldbach conjecture
- **GB Times**: 3, 11, 17, 29, 41, 47, 53, 59, 71, 83, 97
- **CE Times**: 7, 14, 23, 35, 44, 50, 56, 65, 77, 89
- **Priority**: 35 (P1) > 29 (P2) > other GB/CE at algo start/end (P3) > mid-algo (P4)
- **Time rule**: Valid when hour+minute, |minute-hour|, or exact minute equals 34, 35, or 36
- **Status**: IMPLEMENTED in `automated-goldbach/src/goldbach_time.py`

### 4.5 Power of 3 / AMD Cycle
- **Definition**: Accumulation → Manipulation → Distribution — the three phases of a dealing range
- **Accumulation**: Tight range, low volatility consolidation
- **Manipulation**: False breakout of the range (Judas Swing) — grabs liquidity
- **Distribution**: Real move — expansion out of the range in the true direction
- **Parameters**: `range_detection_method`, `manipulation_min_ticks`, `distribution_min_ticks`
- **Output**: `AMD(accumulation_range, manipulation_sweep, distribution_direction, phase=ACCUM|MANIP|DIST)`
- **Notes**: HARD to codify. ICT identifies phases narratively. Mechanical approach: detect consolidation range → sweep of one side → expansion from the other side.

### 4.6 IPDA Data Ranges
- **Definition**: The Interbank Price Delivery Algorithm references 20, 40, and 60 trading day lookback windows for unfilled PD arrays
- **Parameters**: `lookback_days` (20, 40, 60), `pd_array_types` (which arrays to scan for)
- **Output**: `IPDARange(lookback, unmitigated_arrays[], nearest_array)`
- **Notes**: Testable hypothesis — do unmitigated PD arrays from 20/40/60 days ago attract price more than random S/R levels?

---

## 5. Price Zone Primitives

These define where in the price range a setup occurs — critical for filtering.

### 5.1 Premium / Discount Zone
- **Definition**: Above equilibrium (50%) of a range = Premium, below = Discount
- **Range**: Defined by the nearest HTF swing high and swing low
- **Parameters**: `htf_timeframe`, `swing_lookback`
- **Output**: `PremiumDiscount(equilibrium_price, zone=PREMIUM|DISCOUNT|EQUILIBRIUM, pct_from_eq)`
- **Notes**: Core ICT filter — only buy in discount, only sell in premium. Simple to implement, powerful filter.

### 5.2 Optimal Trade Entry (OTE)
- **Definition**: The 62% - 79% retracement zone of a displacement leg
- **Parameters**: `leg_high`, `leg_low` (the displacement/impulse leg)
- **Output**: `OTE(zone_high, zone_low, fib_618, fib_705, fib_79)`
- **Notes**: ICT's sweet spot for entries. Often coincides with an OB or FVG within the zone.

### 5.3 Consequent Encroachment (CE)
- **Definition**: The 50% (midpoint) of any PD array
- **Applies to**: FVG, OB, Breaker, RB, Void — any PD array has a CE
- **Parameters**: `pd_array`
- **Output**: `CE(price_level, parent_array)`
- **Notes**: ICT teaches CE as a precision entry — price often reacts at the exact midpoint. Already calculated as part of each PD array output above.

### 5.4 Retracement Band / "Fiddy Band" (Proprietary)
- **Definition**: 40-60% retracement zone of a PD array's range
- **Parameters**: `pd_array`, `band_pct_low` (0.40), `band_pct_high` (0.60)
- **Output**: `FiddyBand(high, low, parent_array)`
- **Notes**: Proprietary refinement. More forgiving than exact CE but more precise than full OTE zone.

---

## 6. Primitive Composition Rules

Not all combinations of primitives are valid. The platform must enforce structural constraints:

### Valid Composition Patterns
1. **HTF bias → LTF entry**: Always establish direction on higher timeframe before entering on lower
2. **Structure before arrays**: BOS/CHoCH must exist before looking for PD arrays in that direction
3. **Displacement validates OBs**: An Order Block requires displacement — no displacement, no OB
4. **Sweep before reversal**: Turtle Soup / Judas Swing requires a liquidity level to sweep
5. **Time filters are AND conditions**: Kill zones and macros narrow the window, they don't generate signals alone

### Invalid / Nonsensical Combinations
1. Buying in premium without a specific override reason
2. Selling in discount without a specific override reason
3. Looking for bullish OB in a bearish external structure (unless CHoCH just occurred)
4. FVG entry without any structural context
5. Multiple conflicting time filters (can't be in London KZ and NY AM KZ simultaneously)

### Composition Template (How Strategies Are Built)
```
STRATEGY = {
    htf_bias:       [TimeFrame, StructurePrimitive],      # "H4 BOS bullish"
    poi:            [PDAArray],                            # "H1 OB in discount"
    ltf_confirm:    [StructurePrimitive, PDAArray?],       # "M5 CHoCH + FVG"
    entry:          [EntryModel],                          # "CE of M5 FVG"
    time_filter:    [TimePrimitive],                       # "NY AM kill zone"
    liquidity:      [LiquidityPrimitive?],                 # "SSL swept before entry"
    invalidation:   [price_level | structure_break],       # Stop logic
    target:         [LiquidityPrimitive | price_level],    # "BSL above"
}
```

---

## 7. Primitive Count Summary

| Domain | Count | Implemented (in automated-goldbach) |
|---|---|---|
| Market Structure | 5 | 0 |
| PD Arrays | 8 | 4 (FVG, OB, RB, Goldbach Swing) |
| Liquidity | 7 | 0 |
| Time | 6 | 1 (Goldbach Time) |
| Price Zones | 4 | 1 (Fiddy Band, partial) |
| **Total** | **30** | **6** |

24 primitives to build. 6 already exist. The PD array domain is furthest along.
