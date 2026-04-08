"""
Breaker Block detection.

A Breaker Block is an Order Block that was MITIGATED (price closed through it)
and now flips polarity — acting as S/R on the opposite side.

Bullish Breaker: former BEARISH OB that was broken to the upside → now support.
Bearish Breaker: former BULLISH OB that was broken to the downside → now resistance.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.pd_arrays.order_block import OrderBlock, OBStatus, detect_order_blocks, update_ob_status


class BreakerStatus(Enum):
    UNTESTED = "untested"   # formed but price hasn't returned
    TESTED   = "tested"     # price returned and reacted
    FAILED   = "failed"     # price closed through the breaker itself


@dataclass
class BreakerBlock(Detection):
    """An Order Block that flipped polarity after mitigation."""
    direction:    Direction      # new polarity (BULL = now acts as support)
    high:         float
    low:          float
    midpoint:     float
    original_ob:  OrderBlock     # the OB that was broken
    break_bar:    int            # bar that broke through the OB
    status:       BreakerStatus = BreakerStatus.UNTESTED


def detect_breakers(
    df: pd.DataFrame,
    displacement_threshold: float = 0.0,
    ob_lookback: int = 5,
    timeframe: str = "unknown",
) -> list[BreakerBlock]:
    """
    Detect Breaker Blocks.

    Steps:
    1. Detect all Order Blocks.
    2. Update mitigation status.
    3. Mitigated OBs become Breakers with flipped polarity.

    Args:
        df:                      OHLC DataFrame.
        displacement_threshold:  Passed to OB detection.
        ob_lookback:             Passed to OB detection.
        timeframe:               Label for outputs.

    Returns:
        List of BreakerBlock detections.
    """
    validate_ohlc(df)
    obs = detect_order_blocks(df, displacement_threshold, ob_lookback, timeframe)
    obs = update_ob_status(obs, df)

    results: list[BreakerBlock] = []

    for ob in obs:
        if ob.status != OBStatus.MITIGATED:
            continue

        # Find the bar that mitigated the OB
        break_bar = None
        for i in range(len(df)):
            bar = df.iloc[i]
            if bar["timestamp"] <= ob.timestamp:
                continue
            if ob.direction == Direction.BULL and bar["close"] < ob.low:
                break_bar = i
                break
            if ob.direction == Direction.BEAR and bar["close"] > ob.high:
                break_bar = i
                break

        if break_bar is None:
            continue

        # Flip the polarity
        new_direction = Direction.BEAR if ob.direction == Direction.BULL else Direction.BULL
        break_candle  = df.iloc[break_bar]

        # Confidence inherited from OB, slightly reduced (flip introduces uncertainty)
        confidence = round(ob.confidence * 0.9, 3)

        results.append(BreakerBlock(
            timestamp    = break_candle["timestamp"],
            confidence   = confidence,
            forming_bars = ob.forming_bars + [break_bar],
            timeframe    = timeframe,
            direction    = new_direction,
            high         = ob.high,
            low          = ob.low,
            midpoint     = ob.midpoint,
            original_ob  = ob,
            break_bar    = break_bar,
        ))

    results.sort(key=lambda x: x.timestamp)
    return results


def update_breaker_status(breakers: list[BreakerBlock], df: pd.DataFrame) -> list[BreakerBlock]:
    """Update breaker test/fail status from subsequent price action."""
    for bb in breakers:
        for i in range(len(df)):
            bar = df.iloc[i]
            if bar["timestamp"] <= bb.timestamp:
                continue

            if bb.direction == Direction.BULL:
                if bb.low <= bar["low"] <= bb.high:
                    bb.status = BreakerStatus.TESTED
                if bar["close"] < bb.low:
                    bb.status = BreakerStatus.FAILED
                    break
            else:
                if bb.low <= bar["high"] <= bb.high:
                    bb.status = BreakerStatus.TESTED
                if bar["close"] > bb.high:
                    bb.status = BreakerStatus.FAILED
                    break

    return breakers
