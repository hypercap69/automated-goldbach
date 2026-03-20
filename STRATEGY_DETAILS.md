# Goldbach Trading Strategy — Complete Reference

> This document is the single source of truth for the Automated Goldbach strategy.
> Any agent (Codex, Claude, LangChain, or human) should be able to pick up from
> here and continue implementation without additional context.

---

## 1. Theoretical Foundation: The Goldbach Conjecture

The Goldbach Conjecture states that every even integer greater than 2 can be
expressed as the sum of two prime numbers. This strategy applies Goldbach
principles to market timing — the hypothesis is that algorithmic market
structure respects prime-number-derived time intervals on the 24-hour clock.

### 1.1 Goldbach Numbers (GB Times)

These are **prime numbers** that define the core swing-timing framework:

| GB | Prime? | Clock meaning |
|----|--------|---------------|
| 3  | Yes | hour+minute=3, \|minute-hour\|=3, or minute=3 |
| 11 | Yes | hour+minute=11, \|minute-hour\|=11, or minute=11 |
| 17 | Yes | hour+minute=17, \|minute-hour\|=17, or minute=17 |
| 29 | Yes | hour+minute=29, \|minute-hour\|=29, or minute=29 |
| 41 | Yes | hour+minute=41, \|minute-hour\|=41, or minute=41 |
| 47 | Yes | hour+minute=47, \|minute-hour\|=47, or minute=47 |
| 53 | Yes | hour+minute=53, \|minute-hour\|=53, or minute=53 |
| 59 | Yes | hour+minute=59, \|minute-hour\|=59, or minute=59 |
| 71 | Yes | hour+minute=71 (rare on 24hr clock — max h+m=23+59=82) |
| 83 | Yes | hour+minute=83 (near-miss: 23+59=82; reachable via \|minute-hour\| only in theory) |
| 97 | Yes | Exceeds 24hr clock range — theoretical only |

**Clock Rule**: A time `HH:MM` (Zurich 24hr) is a valid GB time for value `N` when:
- `minute == N (+-1)`, OR
- `hour + minute == N (+-1)`, OR
- `|minute - hour| == N (+-1)`

### 1.2 Consequent Encroachment (CE) Times

CE times are the **midpoints between consecutive GB primes**. They represent
the equilibrium point (50% retracement) between two Goldbach levels — where
price seeks to "encroach" into the next GB zone.

| GB Pair | CE (Midpoint) | Calculation |
|---------|---------------|-------------|
| 3 -> 11  | **7**  | (3+11)/2 = 7 |
| 11 -> 17 | **14** | (11+17)/2 = 14 |
| 17 -> 29 | **23** | (17+29)/2 = 23 |
| 29 -> 41 | **35** | (29+41)/2 = 35 |
| 41 -> 47 | **44** | (41+47)/2 = 44 |
| 47 -> 53 | **50** | (47+53)/2 = 50 |
| 53 -> 59 | **56** | (53+59)/2 = 56 |
| 59 -> 71 | **65** | (59+71)/2 = 65 |
| 71 -> 83 | **77** | (71+83)/2 = 77 |
| 83 -> 97 | **90** | (83+97)/2 = 90 (CE), 89 is prime but not the CE midpoint |

**Key insight**: 35 is the CE of 29. This is why 35 has the highest priority
in the system — it is both a CE time and the midpoint of the most tradeable
GB pair (29-41).

### 1.3 Complete Time Table

```
GB TIMES:  3   11   17   29   41   47   53   59   71   83   97
CE TIMES:    7   14   23   35   44   50   56   65   77   90
```

CE times are used for both **confirmation and entry**. The same clock rule applies to CE times:
- `minute == CE (+-1)`, OR
- `hour + minute == CE (+-1)`, OR
- `|minute - hour| == CE (+-1)`

---

## 2. The Algo Path

The Algo Path is a **sequence of time-based price movements** that price
action follows. It defines the order in which the market creates swings
through GB/CE times. There are two paths:

### 2.1 Path 1

```
00 -> 11(14 CE) -> 41(44 CE) -> 3(7 CE) -> 17(23 CE) -> 29(35 CE)
```

Reading: Price moves from the 00:00 session open, creates a swing at GB-11
(or CE-14), then swings to GB-41 (or CE-44), then GB-3 (or CE-7),
then GB-17 (or CE-23), and terminates at GB-29 (or CE-35).

Note: 71 is included in the path definition (29/71) but NOT favoured
because the value 71 rarely materialises as a valid sum on the 24hr clock.

### 2.2 Path 2

```
3(7 CE) -> 59(65 CE) -> 17(23 CE) -> 11(14 CE) -> 47/53(50/56 CE) -> 29(35 CE)
```

### 2.3 Algo Termination/Initiation Points

Both paths converge on **29(35 CE)** as the terminal point. The
beginning and end of the algo path represent the **highest-probability
swing zones** because this is where the largest moves originate.

| Transition | GB(CE) | Significance |
|------------|--------|-------------|
| 47/53(50/56 CE) -> 29(35 CE) | End of Path 2 | Terminal swing |
| 17(23 CE) -> 29(35 CE) | Penultimate -> terminal | Late-algo move |
| 00-11(14 CE) -> 29(35 CE) | Start to terminal | Full algo range |
| 3(7 CE) -> 29(35 CE) | Path 2 start -> end | Full Path 2 range |

**These transitions are valid in BOTH directions** (the market can run
the algo forward or reverse).

---

## 2.4 Transition Maps (ASCII)

### 2.4.1 Transition Map (Adjacency)

```
[00]      -> [11/14] -> [00]
[00]      -> [29/35]

[03/07]   -> [29/35]
[03/07]   -> [59/65]

[17/23]   -> [29/35] -> [71]

[47/50/53/56] -> [29/35]

[29/35]   -> [00]
[29/35]   -> [03/07]
[29/35]   -> [17/23]
[29/35]   -> [47/50/53/56]
```

### 2.4.2 Algo Paths (Forward)

```
Algo Path 1:
00 -> 11/14 -> 41/44 -> 03/07 -> 17/23 -> 29/35 (-> 71 optional)

Algo Path 2:
03/07 -> 59/65 -> 17/23 -> 11/14 -> 47/50/53/56 -> 29/35
```

### 2.4.3 Reverse Emphasis

```
Reverse Algo 1:
29/35 -> 00

Reverse Algo 2:
29/35 -> 03/07
```

---

## 2.5 Pattern Archetypes (Deterministic Reference)

These compress the diagrams into a small set of repeatable swing templates.
Each archetype is only valid when **time + HTF PD array confluence** is present.

### Archetype A — 23/17/03/07/00 → 29/35 (Terminal swing)

**Narrative:** price sweeps liquidity at a lower cluster (A), reclaims, and runs
to the terminal cluster (C) at 29/35.

```
Liquidity(A)     Liquidity(B)             C
   A  ──╮            B  ──╮             29/35
       ╰───╮               ╰───────╮
           ╰───────────────╯       ╰──►
   23/17/03/07/00            29/35
```

**Entry filter:** 1m confirmation at 29/35 (±1) after HTF PD array engagement.

---

### Archetype B — 29/35 → 47/50/53/56 (Extension / End of Algo 2)

**Narrative:** 29/35 acts as a launch point; price runs to the 47/50/53/56 cluster.

```
29/35        Liquidity(A)          C
  A ──╮         A  ──╮         47/50/53/56
      ╰──╮           ╰──╮
         ╰────────────╯ ╰────►
```

**Entry filter:** 1m confirmation at 29/35 (±1) with HTF PD array alignment.

---

### Archetype C — 47/50/53/56 → 29/35 (Reversal to terminal)

**Narrative:** liquidity taken at the 47/50/53/56 cluster, then reversal into 29/35.

```
Liquidity(A)         29/35 (C)
   A  ──╮                C
       ╰──╮           ──╮
          ╰──────────╯  ╰──►
47/50/53/56           29/35
```

**Entry filter:** HTF PD array engagement + 1m confirmation at 29/35 (±1).

---

### Archetype D — 29/35 → 00 or 03/07 (Reverse Algo)

**Narrative:** a reversal from 29/35 into the start of Algo 1 or Algo 2.

```
29/35 (A)             C
  A ──╮           00 or 03/07
      ╰──╮       ──╮
         ╰────────╯ ╰──►
```

**Entry filter:** 1m confirmation at 29/35 (±1) after HTF PD array engagement.

---

## 3. Trading Rules

### 3.1 Priority Hierarchy

| Priority | Time Value | Type | Rationale |
|----------|-----------|------|-----------|
| **P1 (Highest)** | 35 | CE of 29 | Primary market maker reference |
| **P2** | 29 | GB | Algo path terminal; 35 is its CE |
| **P3** | Other GB/CE at algo start/end | GB/CE | Beginning/end of algo transitions |
| **P4 (Lowest)** | Mid-algo GB/CE times | GB/CE | Lower probability, smaller moves |

### 3.2 Core Filter: Trade Beginning and End of Algo

Because the algo path contains many potential swing points, a **filter**
is required to focus on high-probability setups:

> **Only trade the beginning or end of the algo path.**
> These are where the biggest moves occur.

Mid-algo swings are lower probability and produce smaller moves.
They are noted but not traded.

### 3.3 Multi-Timeframe Confluence Requirement

Signals are NOT traded ad hoc. They require **confluence** with a higher
timeframe PD array:

```
Step 1: Identify a 27-minute PD array (FVG, OB, RB, or Goldbach Swing)
Step 2: Wait for price to engage the 27-minute PD array
Step 3: Drop to 1-minute chart
Step 4: Look for a beginning-of-algo or end-of-algo reaction at a GB/CE time
Step 5: If reaction occurs at a P1/P2 time -> high-conviction entry
```

### 3.3.1 Retracement Zone Classification (Option A / Option B)

Option A (Primary): If an active 27-minute PD array exists for the current algo leg, its bounds define the retracement zone and the 40-60% band. LTF does not define the zone.

Option B (Fallback): If no active 27-minute PD array exists for the current algo leg, a 1-minute PD array may define a temporary zone. Option B is disabled as soon as a 27-minute PD array forms or at the end of the current 90-minute cycle (whichever comes first).

### 3.3.2 Retracement Band (Fiddy Band)

The valid retracement band is 40-60% of the PD array range (use the PD array high/low or FVG bounds). The band is valid only after the PD array has formed. Prefer retracements that return into a PD array aligned with the active algo path, with highest weight at 29/35.

### 3.3.3 LTF Confirmation (Entry Trigger)

Entry confirmation must occur inside the band and at a GB/CE time (+/-1), or within the next 1-3 one-minute candles. Accept any one of:

- Engulfing close that takes out the prior candle body and breaks the most recent 1-minute swing high/low.
- MSS/displacement: close beyond the most recent 1-minute swing high/low with a 1-minute FVG formed in the direction of the break.
- Mitigated OB -> FVG forms inside mitigated OB -> entry on return to that FVG.

### 3.4 Behavior at 29 and 35

When price interacts with 29 or 35 (or their CE/GB twins), classify the reaction. These classifications are only valid when the retracement zone is anchored to the algo path (prefer 29/35 clusters).

- Turtle Soup: price sweeps beyond the level by at least 1 tick and closes back inside the level within 1-3 one-minute candles. This is a reversal signal back toward the prior range.
- Clean Displacement: price closes beyond the level and prints a 1-minute FVG in the breakout direction, confirming MSS. After displacement, look for retracement into the next PD array in the direction of the move.


### 3.5 Session Phases (Zurich Time, 90-minute cycles)

These phases **replace** generic London/NY AM/NY pre-market windows.
All time gating uses the phase windows below.

#### London Session (CET)

| Phase | Eastern | Zurich (CET) |
|-------|---------|---------------|
| Accumulation | 02:30 – 04:00 | 08:30 – 10:00 |
| Manipulation | 04:00 – 05:30 | 10:00 – 11:30 |
| Distribution | 05:30 – 07:00 | 11:30 – 13:00 |

#### NY AM Session (CET)

| Phase | Eastern | Zurich (CET) |
|-------|---------|---------------|
| Accumulation | 07:00 – 08:30 | 13:00 – 14:30 |
| Manipulation | 08:30 – 10:00 | 14:30 – 16:00 |
| Distribution | 10:00 – 11:30 | 16:00 – 17:30 |

**DST Note:** These apply during winter (CET = UTC+1). When summer time starts
in Zurich (CEST, UTC+2), re-check the offset because US and EU shift on different
weekends.

### 3.6 Risk Management

| Parameter | Value | Notes |
|-----------|-------|-------|
| Contracts | 1 (MNQ) | Scale only after validation |
| Stop loss | 25 points | Fixed |
| Target | 50 points | Fixed (2R) |
| Min R:R | 1.5:1 | Do not take < 1.5R setups |
| Max daily loss | $100 | Kill switch |
| Max trades/session | 3 | Prevents overtrading |
| Cooldown after loss | 15 min | Mandatory pause |

---

## 4. PD Arrays (27-Minute Timeframe)

### 4.1 Fair Value Gap (FVG)

A 3-candle imbalance where candle[i-1].high < candle[i+1].low (bullish)
or candle[i-1].low > candle[i+1].high (bearish). Minimum gap: 5 points.

### 4.2 Order Block (OB)

The last opposing candle before a displacement move of >=20 points.
Bullish OB = last bearish candle before bullish displacement.

### 4.3 Rejection Block (RB)

A candle with a significant wick (>=50% of range, >=10 points) showing
a failed auction at a price level.

### 4.4 Goldbach Swing

A previous swing high/low that formed at a valid GB or CE time.
These are the most significant PD arrays because they represent
**time + price confluence from prior algo path runs**.

### 4.5 Mitigation

An array is mitigated (invalidated) when price trades through its zone.
Only unmitigated (active) arrays are used for signal generation.

---

## 5. Signal Generation Flow

```
                    +---------------------+
                    | Is it a GB/CE time?  |
                    | (29 or 35 priority)  |
                    +----------+----------+
                               | Yes
                    +----------v----------+
                    | Is it beginning or   |
                    | end of algo path?    |
                    +----------+----------+
                               | Yes
                    +----------v----------+
                    | Is price at a 27-min |
                    | PD array?            |
                    +----------+----------+
                               | Yes
                    +----------v----------+
                    | Check 1-min for      |
                    | entry confirmation   |
                    +----------+----------+
                               | Entry trigger
                    +----------v----------+
                    | Check risk limits    |
                    | (daily loss, trades) |
                    +----------+----------+
                               | Pass
                    +----------v----------+
                    | EXECUTE SIGNAL       |
                    | + log decision       |
                    +---------------------+
```

---

## 6. Current Implementation Status

### Implemented (Phase 1)

| Module | Status | Notes |
|--------|--------|-------|
| `goldbach_time.py` | **Partial** | Only checks target=35. Missing: target=29, full GB/CE table, algo path awareness |
| `pd_arrays.py` | **Done** | FVG, OB, RB, Goldbach Swing detection on 27-min data |
| `signals.py` | **Partial** | Combines time + arrays but no algo path filter, no priority system, no 29 support |
| `data_feed.py` | **Stub** | CSV loading + 27-min alignment only. No live data feed. |
| `alerts.py` | **Stub** | Logger only. No Telegram/Discord. |
| `config/settings.yaml` | **Done** | All parameters versioned |
| Golden tests | **Added** | Baseline fixtures, not yet executed |

### Gaps to Close

| Gap | Priority | Description |
|-----|----------|-------------|
| **GB-29 as valid target** | P0 | `goldbach_time.py` only checks 35. Must also check 29. |
| **Full GB/CE time table** | P0 | All 11 GB values + 10 CE values should be enumerated and checkable |
| **Algo Path model** | P0 | Path 1 and Path 2 sequences not represented in code |
| **Beginning/End filter** | P0 | No mechanism to identify if current time is at algo start/end |
| **Priority weighting** | P1 | 35 > 29 > other GB/CE — not implemented |
| **Turtle Soup detection** | P1 | False breakout at 29/35 levels — not implemented |
| **1-min entry confirmation** | P2 | Multi-timeframe step-down for entries |
| **Live data feed** | P2 | Tradovate/broker WebSocket integration |
| **Decision log (JSONL)** | P2 | Replay and audit trail for every signal |
| **Telegram alerts** | P3 | Phase 4 of project roadmap |
| **Paper trade logger** | P3 | Phase 5 |
| **Broker integration** | P4 | Phase 6 (Tradovate) |

---

## 7. Algo Path Implementation Specification

For the implementing agent — here is the precise data model:

```python
# Algo path definitions
ALGO_PATH_1 = [
    {"gb": 0,  "ce": None, "position": "start"},
    {"gb": 11, "ce": 14,   "position": "early"},
    {"gb": 41, "ce": 44,   "position": "mid"},
    {"gb": 3,  "ce": 7,    "position": "mid"},
    {"gb": 17, "ce": 23,   "position": "late"},
    {"gb": 29, "ce": 35,   "position": "end"},
]

ALGO_PATH_2 = [
    {"gb": 3,  "ce": 7,    "position": "start"},
    {"gb": 59, "ce": 65,   "position": "early"},
    {"gb": 17, "ce": 23,   "position": "mid"},
    {"gb": 11, "ce": 14,   "position": "mid"},
    {"gb": 47, "ce": 50,   "position": "late"},   # 47/53 pair
    {"gb": 53, "ce": 56,   "position": "late"},   # 47/53 pair
    {"gb": 29, "ce": 35,   "position": "end"},
]

# Tradeable transitions (beginning/end of algo)
HIGH_PROBABILITY_TRANSITIONS = [
    (47, 29), (53, 29),    # End of Path 2 -> terminal
    (17, 29),              # Penultimate -> terminal
    (0, 29), (11, 29),    # Start -> terminal (full range)
    (3, 29),              # Path 2 start -> terminal
    # All above also valid with CE values (50->35, 23->35, 14->35, 7->35)
]

# Full GB/CE lookup
GB_TIMES = [3, 11, 17, 29, 41, 47, 53, 59, 71, 83, 97]
CE_TIMES = [7, 14, 23, 35, 44, 50, 56, 65, 77, 90]
GB_TO_CE = {3:7, 11:14, 17:23, 29:35, 41:44, 47:50, 53:56, 59:65, 71:77, 83:90}
```

---

## 8. Gaps and Items to Clarify (Must Decide)

These rules need to be made explicit so the system is deterministic:

1. **Swing definition**
   - How many candles define a swing high/low?
   - Minimum swing distance (points)?

2. **Priority handling**
   - If 29 and 35 both appear at the same time, is 35 always taken?
   - Does 29 ever override 35 based on context?

3. **Session exclusions**
   - Any no-trade windows within London or NY AM (e.g. news events)?

4. **Which algo path is active?**
   - The strategy defines two paths but does not specify how to determine
     which path the market is currently running. This may require tracking
     the last 2-3 GB swings to infer the sequence.

---

## 9. For the Next Agent

If you are picking up this work:

1. **Read this document first** — it is the strategy bible
2. **Read `PROBLEM_STATEMENT.md`** — it defines determinism requirements
3. **Run the tests**: `cd automated-goldbach && .venv/bin/pytest tests/ -v`
4. **Priority implementation order**:
   - Extend `goldbach_time.py` to support all GB/CE values (not just 35)
   - Add algo path model (`src/algo_path.py`)
   - Add beginning/end filter to `signals.py`
   - Add priority weighting (35 > 29 > others)
   - Add decision log (JSONL) for determinism/replay
5. **Do not break determinism** — all functions must be pure (no `datetime.now()` in signal logic, always inject time)
6. **Config is in `config/settings.yaml`** — all thresholds go there, not in code

### What Claude Identified as Missing from the Reasoning

1. **GB-97 and GB-83 are largely theoretical** — on a 24hr clock (max hour+minute = 23+59 = 82), 83 only hits via |minute-hour| and 97 cannot materialise. The code should handle this gracefully.

2. **CE-89 calculation resolved**: CE of 83/97 is 90. (89 is prime but not the midpoint.)

3. **Algo path direction ambiguity**: Both paths end at 29(35 CE), but transitions are "valid both ways." The implementation needs to handle forward AND reverse traversal. The current code has no concept of path direction.

4. **Turtle Soup vs Displacement at 29/35**: This is a binary classification (false breakout vs continuation) that requires candle-by-candle analysis after a level is tested. This is not yet modelled.

5. **Which algo path is active?**: The strategy defines two paths but doesn't specify how to determine which path the market is currently running. This may require tracking the last 2-3 GB swings to infer the sequence.

---

## 10. Glossary

| Term | Definition |
|------|-----------|
| **GB Time** | A prime number (3, 11, 17, 29, ...) used as a time filter on the 24hr clock |
| **CE Time** | Consequent Encroachment — the midpoint between consecutive GB primes |
| **Algo Path** | The sequence of GB/CE times that price traverses to create swings |
| **PD Array** | Premium/Discount Array — a price zone (FVG, OB, RB, or Goldbach Swing) on the 27-min chart |
| **FVG** | Fair Value Gap — 3-candle imbalance |
| **OB** | Order Block — last opposing candle before displacement |
| **RB** | Rejection Block — candle with significant wick showing failed auction |
| **Goldbach Swing** | A swing high/low that formed at a valid GB or CE time |
| **Turtle Soup** | A false breakout beyond a key level that reverses — liquidity grab pattern |
| **Displacement** | A strong directional move (>=20 points) that breaks through a level cleanly |
| **Mitigation** | When price trades through a PD array, invalidating it |
| **Confluence** | Multiple independent factors aligning (time + price + structure) |
| **HTF** | Higher Timeframe (27-minute in this strategy) |
| **LTF** | Lower Timeframe (1-minute for entry confirmation) |

---

## 11. Baseline and Determinism Plan

- Use a fixed OHLC dataset (27-minute bars) for deterministic baseline testing.
- Encode expected arrays and signals in golden tests.
- Add a real-data baseline later using broker exports, if desired.
- All future changes should update this document first, then code.
