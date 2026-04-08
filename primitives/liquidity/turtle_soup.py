"""
Turtle Soup detection.

A Turtle Soup is a Liquidity Sweep that reverses IMMEDIATELY — a fast false
breakout. Speed of reversal is the distinguishing characteristic.

Named after Linda Raschke's pattern but with ICT's liquidity framing.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.liquidity.sweep import LiquiditySweep, detect_liquidity_sweeps


@dataclass
class TurtleSoup(Detection):
    """Fast-reversal liquidity sweep."""
    sweep:              LiquiditySweep
    reversal_bar:       int     # iloc of the reversal candle
    reversal_speed_bars: int    # how many bars to complete reversal


def detect_turtle_soup(
    df: pd.DataFrame,
    confirmation_bars: int = 3,
    cluster_tolerance: float = 0.0,
    min_penetration: float = 0.0,
    max_dwell_bars: int = 3,
    max_reversal_bars: int = 2,   # ≤ 2 bars = Turtle Soup; > 2 = regular sweep
    timeframe: str = "unknown",
) -> list[TurtleSoup]:
    """
    Detect Turtle Soup patterns.

    A Turtle Soup is a LiquiditySweep where the reversal happened within
    max_reversal_bars bars. The faster the reversal, the stronger the signal.

    Args:
        df:                  OHLC DataFrame.
        max_reversal_bars:   Maximum bars for the reversal to complete.
                             Default 2 = reversal on same or next bar.
        (others):            Passed to LiquiditySweep detection.
        timeframe:           Label for outputs.

    Returns:
        List of TurtleSoup detections.
    """
    validate_ohlc(df)
    sweeps = detect_liquidity_sweeps(
        df, confirmation_bars, cluster_tolerance,
        min_penetration, max_dwell_bars, timeframe
    )

    results: list[TurtleSoup] = []

    for sweep in sweeps:
        if len(sweep.forming_bars) < 2:
            # Wick reversal on same bar — fastest possible, counts as 1
            speed = 1
            reversal_bar = sweep.sweep_bar
        else:
            speed = sweep.forming_bars[-1] - sweep.sweep_bar
            reversal_bar = sweep.forming_bars[-1]

        if speed > max_reversal_bars:
            continue

        # Confidence boost: faster reversal = stronger conviction
        speed_boost = round((max_reversal_bars - speed + 1) / max_reversal_bars * 0.2, 3)
        confidence  = round(min(1.0, sweep.confidence + speed_boost), 3)

        bar = df.iloc[reversal_bar]
        results.append(TurtleSoup(
            timestamp           = bar["timestamp"],
            confidence          = confidence,
            forming_bars        = sweep.forming_bars,
            timeframe           = timeframe,
            sweep               = sweep,
            reversal_bar        = reversal_bar,
            reversal_speed_bars = speed,
        ))

    results.sort(key=lambda x: x.timestamp)
    return results
