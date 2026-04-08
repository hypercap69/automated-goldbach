"""
Liquidity Void detection.

A single large-body candle representing an imbalance — distinct from FVG
which is a 3-candle pattern. Price often returns to fill the void.

Bullish void: large green candle body (unfilled buy-side gap).
Bearish void: large red candle body (unfilled sell-side gap).
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc


@dataclass
class LiquidityVoid(Detection):
    """A single-candle price imbalance / void zone."""
    direction:  Direction
    open:       float
    close:      float
    high:       float
    low:        float
    body_size:  float


def detect_liquidity_voids(
    df: pd.DataFrame,
    min_body_points: float = 0.0,   # 0 = auto (2× average body)
    timeframe: str = "unknown",
) -> list[LiquidityVoid]:
    """
    Detect Liquidity Voids.

    Args:
        df:               OHLC DataFrame.
        min_body_points:  Minimum candle body size in points.
                          If 0, defaults to 2× average body.
        timeframe:        Label for outputs.

    Returns:
        List of LiquidityVoid detections.
    """
    validate_ohlc(df)

    avg_body = (df["close"] - df["open"]).abs().mean()
    threshold = min_body_points if min_body_points > 0 else avg_body * 2

    results: list[LiquidityVoid] = []

    for i in range(len(df)):
        bar  = df.iloc[i]
        body = abs(bar["close"] - bar["open"])

        if body < threshold:
            continue

        is_bull = bar["close"] > bar["open"]
        conf    = min(1.0, body / (threshold * 2))

        results.append(LiquidityVoid(
            timestamp    = bar["timestamp"],
            confidence   = round(conf, 3),
            forming_bars = [i],
            timeframe    = timeframe,
            direction    = Direction.BULL if is_bull else Direction.BEAR,
            open         = bar["open"],
            close        = bar["close"],
            high         = bar["high"],
            low          = bar["low"],
            body_size    = round(body, 4),
        ))

    return results
