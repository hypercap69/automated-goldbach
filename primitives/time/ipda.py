"""
IPDA (Interbank Price Delivery Algorithm) Data Range detection.

The IPDA references 20, 40, and 60 trading-day lookback windows.
Unmitigated PD arrays from these lookback periods are considered
high-probability draws on liquidity.

Testable hypothesis: do unmitigated PD arrays from 20/40/60 days ago
attract price more than random S/R levels?
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Union

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.pd_arrays.fvg import FVG, detect_fvg, update_fvg_status
from primitives.pd_arrays.order_block import OrderBlock, detect_order_blocks, update_ob_status

IPDA_LOOKBACKS = [20, 40, 60]  # trading days

PDArrayType = Union[FVG, OrderBlock]


@dataclass
class IPDARange(Detection):
    """Unmitigated PD arrays within an IPDA lookback window."""
    lookback_days:      int
    unmitigated_arrays: list[PDArrayType] = field(default_factory=list)
    nearest_array:      PDArrayType | None = None
    current_price:      float = 0.0


def detect_ipda_ranges(
    df: pd.DataFrame,
    trading_days_per_year: int = 252,
    bars_per_day: int = 0,          # 0 = auto-detect from df
    min_gap_points: float = 2.0,
    displacement_threshold: float = 0.0,
    timeframe: str = "unknown",
) -> list[IPDARange]:
    """
    Detect IPDA data ranges and the unmitigated PD arrays within each.

    Args:
        df:                      OHLC DataFrame.
        trading_days_per_year:   For bars_per_day auto-detection.
        bars_per_day:            Bars in one trading day. If 0, estimated from df.
        min_gap_points:          Passed to FVG detection.
        displacement_threshold:  Passed to OB detection.
        timeframe:               Label for outputs.

    Returns:
        List of IPDARange (one per lookback period: 20, 40, 60 days).
    """
    validate_ohlc(df)

    if len(df) == 0:
        return []

    # Auto-detect bars per day
    if bars_per_day == 0:
        # Estimate from unique dates in df
        unique_dates = df["timestamp"].dt.date.nunique()
        bars_per_day = max(1, len(df) // max(1, unique_dates))

    current_price = df.iloc[-1]["close"]
    last_ts       = df.iloc[-1]["timestamp"]

    # Detect all arrays across full history
    fvgs = detect_fvg(df, min_gap_points, timeframe)
    fvgs = update_fvg_status(fvgs, df)

    obs  = detect_order_blocks(df, displacement_threshold, timeframe=timeframe)
    obs  = update_ob_status(obs, df)

    all_arrays: list[PDArrayType] = [a for a in fvgs if a.status.value != "mitigated"]
    all_arrays += [o for o in obs if o.status.value != "mitigated"]

    results: list[IPDARange] = []

    for lookback in IPDA_LOOKBACKS:
        cutoff_bars = lookback * bars_per_day
        cutoff_idx  = max(0, len(df) - cutoff_bars)
        cutoff_ts   = df.iloc[cutoff_idx]["timestamp"]

        # Arrays that formed WITHIN the lookback window and are still unmitigated
        window_arrays = [
            a for a in all_arrays
            if a.timestamp >= cutoff_ts
        ]

        # Find nearest unmitigated array to current price
        nearest = None
        min_dist = float("inf")
        for arr in window_arrays:
            mid = getattr(arr, "midpoint", (arr.high + arr.low) / 2)
            dist = abs(mid - current_price)
            if dist < min_dist:
                min_dist = dist
                nearest = arr

        conf = round(0.5 + 0.1 * len(window_arrays), 3)

        results.append(IPDARange(
            timestamp          = last_ts,
            confidence         = min(1.0, conf),
            forming_bars       = [],
            timeframe          = timeframe,
            lookback_days      = lookback,
            unmitigated_arrays = window_arrays,
            nearest_array      = nearest,
            current_price      = current_price,
        ))

    return results
