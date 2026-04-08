"""
Swing High / Swing Low detection.

Foundation for all structure primitives. A swing is a local price extreme
confirmed by N bars on each side.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc


@dataclass
class SwingPoint(Detection):
    """A confirmed swing high or swing low."""
    direction:    Direction   # HIGH or LOW (mapped to BULL/BEAR for symmetry)
    price:        float       # The extreme price level
    confirmed_at: datetime    # When the Nth confirmation bar closed
    bar_index:    int         # iloc index of the swing candle itself

    @property
    def is_high(self) -> bool:
        return self.direction == Direction.BEAR   # swing high = potential bear supply

    @property
    def is_low(self) -> bool:
        return self.direction == Direction.BULL   # swing low  = potential bull demand


def detect_swings(
    df: pd.DataFrame,
    confirmation_bars: int = 3,
    timeframe: str = "unknown",
) -> list[SwingPoint]:
    """
    Detect swing highs and lows.

    A swing high at bar[i]: high[i] > high[i-n..i-1] AND high[i] > high[i+1..i+n]
    A swing low  at bar[i]: low[i]  < low[i-n..i-1]  AND low[i]  < low[i+1..i+n]

    Args:
        df:                 OHLC DataFrame with 'timestamp' column.
        confirmation_bars:  Bars required on each side (default 3).
        timeframe:          Label for the output detections.

    Returns:
        List of SwingPoint detections sorted chronologically.
    """
    validate_ohlc(df)
    n = confirmation_bars
    results: list[SwingPoint] = []

    if len(df) < 2 * n + 1:
        return results

    for i in range(n, len(df) - n):
        candle     = df.iloc[i]
        left_slice = df.iloc[i - n : i]
        right_slice = df.iloc[i + 1 : i + n + 1]

        # ── Swing High ──────────────────────────────────────────────────────
        if (candle["high"] > left_slice["high"].max() and
                candle["high"] > right_slice["high"].max()):

            # Confidence: how dominant is this high vs neighbours?
            max_neighbour = max(left_slice["high"].max(), right_slice["high"].max())
            gap = candle["high"] - max_neighbour
            avg_range = (df["high"] - df["low"]).mean()
            confidence = min(1.0, gap / avg_range) if avg_range > 0 else 0.5

            confirmed_bar = df.iloc[i + n]
            results.append(SwingPoint(
                timestamp    = confirmed_bar["timestamp"],
                confidence   = round(confidence, 3),
                forming_bars = list(range(i - n, i + n + 1)),
                timeframe    = timeframe,
                direction    = Direction.BEAR,
                price        = candle["high"],
                confirmed_at = confirmed_bar["timestamp"],
                bar_index    = i,
            ))

        # ── Swing Low ───────────────────────────────────────────────────────
        if (candle["low"] < left_slice["low"].min() and
                candle["low"] < right_slice["low"].min()):

            max_neighbour = min(left_slice["low"].min(), right_slice["low"].min())
            gap = max_neighbour - candle["low"]
            avg_range = (df["high"] - df["low"]).mean()
            confidence = min(1.0, gap / avg_range) if avg_range > 0 else 0.5

            confirmed_bar = df.iloc[i + n]
            results.append(SwingPoint(
                timestamp    = confirmed_bar["timestamp"],
                confidence   = round(confidence, 3),
                forming_bars = list(range(i - n, i + n + 1)),
                timeframe    = timeframe,
                direction    = Direction.BULL,
                price        = candle["low"],
                confirmed_at = confirmed_bar["timestamp"],
                bar_index    = i,
            ))

    results.sort(key=lambda x: x.timestamp)
    return results
