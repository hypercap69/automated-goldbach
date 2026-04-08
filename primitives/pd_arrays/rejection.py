"""
Rejection Block (RB) detection.

A candle with a long wick (≥ min_wick_pct of total range) indicating a
failed auction at a price level.

Bullish RB: long lower wick — buyers rejected lower prices.
Bearish RB: long upper wick — sellers rejected higher prices.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc


@dataclass
class RejectionBlock(Detection):
    """A rejection wick zone."""
    direction:  Direction
    wick_high:  float    # top of the rejection wick
    wick_low:   float    # bottom of the rejection wick
    body_high:  float
    body_low:   float
    wick_pct:   float    # wick as % of total bar range


def detect_rejection_blocks(
    df: pd.DataFrame,
    min_wick_pct: float = 0.50,
    min_wick_points: float = 2.0,
    timeframe: str = "unknown",
) -> list[RejectionBlock]:
    """
    Detect Rejection Blocks.

    Args:
        df:               OHLC DataFrame.
        min_wick_pct:     Minimum wick as fraction of total candle range (default 50%).
        min_wick_points:  Minimum wick size in points.
        timeframe:        Label for outputs.

    Returns:
        List of RejectionBlock detections.
    """
    validate_ohlc(df)
    results: list[RejectionBlock] = []

    for i in range(len(df)):
        bar         = df.iloc[i]
        total_range = bar["high"] - bar["low"]
        if total_range == 0:
            continue

        body_high = max(bar["open"], bar["close"])
        body_low  = min(bar["open"], bar["close"])
        upper_wick = bar["high"] - body_high
        lower_wick = body_low   - bar["low"]

        # Bearish rejection: long upper wick
        upper_pct = upper_wick / total_range
        if upper_pct >= min_wick_pct and upper_wick >= min_wick_points:
            results.append(RejectionBlock(
                timestamp    = bar["timestamp"],
                confidence   = round(min(1.0, upper_pct), 3),
                forming_bars = [i],
                timeframe    = timeframe,
                direction    = Direction.BEAR,
                wick_high    = bar["high"],
                wick_low     = body_high,
                body_high    = body_high,
                body_low     = body_low,
                wick_pct     = round(upper_pct, 3),
            ))

        # Bullish rejection: long lower wick
        lower_pct = lower_wick / total_range
        if lower_pct >= min_wick_pct and lower_wick >= min_wick_points:
            results.append(RejectionBlock(
                timestamp    = bar["timestamp"],
                confidence   = round(min(1.0, lower_pct), 3),
                forming_bars = [i],
                timeframe    = timeframe,
                direction    = Direction.BULL,
                wick_high    = body_low,
                wick_low     = bar["low"],
                body_high    = body_high,
                body_low     = body_low,
                wick_pct     = round(lower_pct, 3),
            ))

    return results
