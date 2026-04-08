"""
Fair Value Gap (FVG) detection.

3-candle imbalance: candle[i-1].high < candle[i+1].low (bullish)
                or  candle[i-1].low  > candle[i+1].high (bearish)

Lifecycle: ACTIVE → PARTIALLY_FILLED → MITIGATED
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import pandas as pd

from primitives.base import Detection, Direction, Status, validate_ohlc


class FVGStatus(Enum):
    ACTIVE           = "active"
    PARTIALLY_FILLED = "partially_filled"
    MITIGATED        = "mitigated"


@dataclass
class FVG(Detection):
    """A Fair Value Gap imbalance zone."""
    direction:  Direction
    high:       float
    low:        float
    midpoint:   float          # Consequent Encroachment (CE) level
    status:     FVGStatus = FVGStatus.ACTIVE
    fill_pct:   float = 0.0    # How much of the gap has been filled (0–1)

    @property
    def size(self) -> float:
        return self.high - self.low


def detect_fvg(
    df: pd.DataFrame,
    min_gap_points: float = 2.0,
    timeframe: str = "unknown",
) -> list[FVG]:
    """
    Detect Fair Value Gaps.

    Args:
        df:              OHLC DataFrame with 'timestamp'.
        min_gap_points:  Minimum gap size to qualify.
        timeframe:       Label for outputs.

    Returns:
        List of FVG detections (status=ACTIVE at detection time).
    """
    validate_ohlc(df)
    results: list[FVG] = []

    if len(df) < 3:
        return results

    for i in range(1, len(df) - 1):
        prev = df.iloc[i - 1]
        mid  = df.iloc[i]
        nxt  = df.iloc[i + 1]

        # Bullish FVG: gap up
        if prev["high"] < nxt["low"]:
            gap = nxt["low"] - prev["high"]
            if gap >= min_gap_points:
                # Confidence: larger gaps relative to ATR = cleaner imbalance
                avg_range = (df["high"] - df["low"]).mean()
                confidence = min(1.0, gap / avg_range) if avg_range > 0 else 0.5
                lo, hi = prev["high"], nxt["low"]
                results.append(FVG(
                    timestamp    = mid["timestamp"],
                    confidence   = round(confidence, 3),
                    forming_bars = [i - 1, i, i + 1],
                    timeframe    = timeframe,
                    direction    = Direction.BULL,
                    high         = hi,
                    low          = lo,
                    midpoint     = (hi + lo) / 2,
                ))

        # Bearish FVG: gap down
        if prev["low"] > nxt["high"]:
            gap = prev["low"] - nxt["high"]
            if gap >= min_gap_points:
                avg_range = (df["high"] - df["low"]).mean()
                confidence = min(1.0, gap / avg_range) if avg_range > 0 else 0.5
                lo, hi = nxt["high"], prev["low"]
                results.append(FVG(
                    timestamp    = mid["timestamp"],
                    confidence   = round(confidence, 3),
                    forming_bars = [i - 1, i, i + 1],
                    timeframe    = timeframe,
                    direction    = Direction.BEAR,
                    high         = hi,
                    low          = lo,
                    midpoint     = (hi + lo) / 2,
                ))

    return results


def update_fvg_status(fvgs: list[FVG], df: pd.DataFrame) -> list[FVG]:
    """
    Update FVG fill status given subsequent price action.

    Partially filled: price entered the FVG zone but didn't close through.
    Mitigated: price closed through the entire zone.
    """
    for fvg in fvgs:
        for i in range(len(df)):
            bar = df.iloc[i]
            if bar["timestamp"] <= fvg.timestamp:
                continue

            if fvg.direction == Direction.BULL:
                # Price entering from above (pullback into bullish FVG)
                if bar["low"] <= fvg.high:
                    penetration = fvg.high - max(bar["low"], fvg.low)
                    fvg.fill_pct = min(1.0, penetration / fvg.size) if fvg.size > 0 else 1.0
                    if bar["close"] < fvg.low:
                        fvg.status = FVGStatus.MITIGATED
                        break
                    elif bar["low"] <= fvg.midpoint:
                        fvg.status = FVGStatus.PARTIALLY_FILLED
            else:
                # Price entering from below (rally into bearish FVG)
                if bar["high"] >= fvg.low:
                    penetration = min(bar["high"], fvg.high) - fvg.low
                    fvg.fill_pct = min(1.0, penetration / fvg.size) if fvg.size > 0 else 1.0
                    if bar["close"] > fvg.high:
                        fvg.status = FVGStatus.MITIGATED
                        break
                    elif bar["high"] >= fvg.midpoint:
                        fvg.status = FVGStatus.PARTIALLY_FILLED

    return fvgs
