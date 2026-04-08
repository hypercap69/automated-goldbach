"""
Propulsion Block detection.

A Propulsion Block is an FVG nested INSIDE an Order Block — the overlap zone.
ICT calls this the "Unicorn" entry model — highest-probability PD array.

The overlap zone is: max(fvg.low, ob.low) to min(fvg.high, ob.high).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.pd_arrays.fvg import FVG, detect_fvg
from primitives.pd_arrays.order_block import OrderBlock, detect_order_blocks


@dataclass
class PropulsionBlock(Detection):
    """FVG nested inside an OB — the overlap zone."""
    direction:    Direction
    high:         float       # overlap zone high
    low:          float       # overlap zone low
    midpoint:     float
    fvg:          FVG
    order_block:  OrderBlock


def detect_propulsion_blocks(
    df: pd.DataFrame,
    min_gap_points: float = 2.0,
    displacement_threshold: float = 0.0,
    ob_lookback: int = 5,
    timeframe: str = "unknown",
) -> list[PropulsionBlock]:
    """
    Detect Propulsion Blocks (FVG ∩ OB overlap zones).

    Args:
        df:                      OHLC DataFrame.
        min_gap_points:          Passed to FVG detection.
        displacement_threshold:  Passed to OB detection.
        ob_lookback:             Passed to OB detection.
        timeframe:               Label for outputs.

    Returns:
        List of PropulsionBlock detections.
    """
    validate_ohlc(df)
    fvgs = detect_fvg(df, min_gap_points, timeframe)
    obs  = detect_order_blocks(df, displacement_threshold, ob_lookback, timeframe)

    results: list[PropulsionBlock] = []

    for fvg in fvgs:
        for ob in obs:
            if fvg.direction != ob.direction:
                continue

            # Must be same direction and OB must precede FVG (OB forms first)
            if ob.timestamp >= fvg.timestamp:
                continue

            # Compute overlap
            overlap_lo = max(fvg.low,  ob.low)
            overlap_hi = min(fvg.high, ob.high)

            if overlap_hi <= overlap_lo:
                continue  # no overlap

            # Confidence = harmonic mean of both components (both must be strong)
            combined = round(
                2 * fvg.confidence * ob.confidence / (fvg.confidence + ob.confidence + 1e-9),
                3
            )

            results.append(PropulsionBlock(
                timestamp    = fvg.timestamp,
                confidence   = combined,
                forming_bars = sorted(set(fvg.forming_bars + ob.forming_bars)),
                timeframe    = timeframe,
                direction    = fvg.direction,
                high         = overlap_hi,
                low          = overlap_lo,
                midpoint     = (overlap_hi + overlap_lo) / 2,
                fvg          = fvg,
                order_block  = ob,
            ))

    results.sort(key=lambda x: x.timestamp)
    return results
