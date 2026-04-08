"""
Power of 3 / AMD Cycle detection.

Accumulation → Manipulation → Distribution.
Three phases of a dealing range:
  - Accumulation:  Tight range, low volatility consolidation.
  - Manipulation:  False breakout of the range (Judas Swing / liquidity grab).
  - Distribution:  Real expansion move out of the range.

Mechanical approach:
  1. Detect consolidation range (N bars within X% of mean range).
  2. Detect sweep of one side of the range.
  3. Detect expansion from the OPPOSITE side.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import numpy as np
import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc


class AMDPhase(Enum):
    ACCUMULATION  = "accumulation"
    MANIPULATION  = "manipulation"
    DISTRIBUTION  = "distribution"


@dataclass
class AMD(Detection):
    """An AMD cycle detection."""
    phase:                AMDPhase
    accum_high:           float
    accum_low:            float
    accum_start_bar:      int
    accum_end_bar:        int
    manipulation_bar:     Optional[int]
    manipulation_sweep:   Optional[Direction]    # which side was swept (BEAR=high swept)
    distribution_bar:     Optional[int]
    distribution_direction: Optional[Direction]  # direction of real move


def detect_amd(
    df: pd.DataFrame,
    accum_bars: int = 10,            # Minimum bars to form accumulation range
    accum_volatility_pct: float = 0.4,  # Range must be < this fraction of avg ATR
    min_sweep_ticks: float = 0.0,    # 0 = auto
    min_expansion_ticks: float = 0.0, # 0 = auto
    timeframe: str = "unknown",
) -> list[AMD]:
    """
    Detect AMD (Power of 3) cycles.

    Args:
        df:                   OHLC DataFrame.
        accum_bars:           Minimum bars for the accumulation phase.
        accum_volatility_pct: Range of accumulation as fraction of avg ATR.
                              Smaller = tighter consolidation required.
        min_sweep_ticks:      Minimum penetration for manipulation sweep.
        min_expansion_ticks:  Minimum move for distribution.
        timeframe:            Label for outputs.

    Returns:
        List of AMD detections.
    """
    validate_ohlc(df)

    avg_atr = (df["high"] - df["low"]).rolling(14).mean().mean()
    sweep_thr = min_sweep_ticks if min_sweep_ticks > 0 else avg_atr * 0.3
    expand_thr = min_expansion_ticks if min_expansion_ticks > 0 else avg_atr * 1.0

    results: list[AMD] = []

    i = 0
    while i < len(df) - accum_bars:
        window = df.iloc[i : i + accum_bars]
        w_high = window["high"].max()
        w_low  = window["low"].min()
        w_range = w_high - w_low

        # Check if this window qualifies as accumulation (tight range)
        if w_range > avg_atr * accum_volatility_pct * accum_bars:
            i += 1
            continue

        accum_start = i
        accum_end   = i + accum_bars - 1

        # Look for manipulation (sweep of range high or low)
        manip_bar    = None
        manip_dir    = None
        dist_bar     = None
        dist_dir     = None

        for j in range(accum_end + 1, min(accum_end + accum_bars * 3, len(df))):
            bar = df.iloc[j]

            if manip_bar is None:
                # Upward manipulation (sweep of range HIGH)
                if bar["high"] > w_high + sweep_thr:
                    manip_bar = j
                    manip_dir = Direction.BEAR  # high was swept
                # Downward manipulation (sweep of range LOW)
                elif bar["low"] < w_low - sweep_thr:
                    manip_bar = j
                    manip_dir = Direction.BULL  # low was swept

            elif dist_bar is None and manip_dir is not None:
                # Distribution: expansion in opposite direction of sweep
                if manip_dir == Direction.BULL:
                    # Low was swept → expect upside distribution
                    if bar["close"] > w_high + expand_thr:
                        dist_bar = j
                        dist_dir = Direction.BULL
                        break
                else:
                    # High was swept → expect downside distribution
                    if bar["close"] < w_low - expand_thr:
                        dist_bar = j
                        dist_dir = Direction.BEAR
                        break

        # Determine current phase and build detection
        if manip_bar is None:
            # Only accumulation found so far
            phase = AMDPhase.ACCUMULATION
            conf  = 0.4
            ts    = df.iloc[accum_end]["timestamp"]
        elif dist_bar is None:
            phase = AMDPhase.MANIPULATION
            conf  = 0.65
            ts    = df.iloc[manip_bar]["timestamp"]
        else:
            phase = AMDPhase.DISTRIBUTION
            conf  = 0.85
            ts    = df.iloc[dist_bar]["timestamp"]

        results.append(AMD(
            timestamp             = ts,
            confidence            = conf,
            forming_bars          = list(range(accum_start, (dist_bar or manip_bar or accum_end) + 1)),
            timeframe             = timeframe,
            phase                 = phase,
            accum_high            = w_high,
            accum_low             = w_low,
            accum_start_bar       = accum_start,
            accum_end_bar         = accum_end,
            manipulation_bar      = manip_bar,
            manipulation_sweep    = manip_dir,
            distribution_bar      = dist_bar,
            distribution_direction = dist_dir,
        ))

        # Advance past this AMD cycle
        i = (dist_bar or manip_bar or accum_end) + 1

    results.sort(key=lambda x: x.timestamp)
    return results
