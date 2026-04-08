"""
Order Block (OB) detection.

Bullish OB: last BEARISH candle before a bullish displacement.
Bearish OB: last BULLISH candle before a bearish displacement.

Lifecycle: UNMITIGATED → MITIGATED (price closes through the OB body).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc


class OBStatus(Enum):
    UNMITIGATED = "unmitigated"
    MITIGATED   = "mitigated"


@dataclass
class OrderBlock(Detection):
    """An Order Block supply/demand zone."""
    direction:           Direction
    high:                float
    low:                 float
    midpoint:            float
    displacement_points: float
    status:              OBStatus = OBStatus.UNMITIGATED


def detect_order_blocks(
    df: pd.DataFrame,
    displacement_threshold: float = 0.0,   # 0 = auto (2× avg body)
    lookback: int = 5,
    timeframe: str = "unknown",
) -> list[OrderBlock]:
    """
    Detect Order Blocks.

    Args:
        df:                      OHLC DataFrame.
        displacement_threshold:  Minimum move after OB to qualify as displacement.
                                 If 0, defaults to 2× average candle body.
        lookback:                How far back to search for the OB candle before
                                 the displacement bar.
        timeframe:               Label for outputs.

    Returns:
        List of OrderBlock detections.
    """
    validate_ohlc(df)

    avg_body = (df["close"] - df["open"]).abs().mean()
    threshold = displacement_threshold if displacement_threshold > 0 else avg_body * 2

    results: list[OrderBlock] = []
    seen_obs: set[int] = set()  # bar indices already claimed as OBs

    for i in range(lookback, len(df) - 1):
        curr = df.iloc[i]
        nxt  = df.iloc[i + 1]

        bull_disp = nxt["close"] - curr["close"]
        bear_disp = curr["close"] - nxt["close"]

        # Bullish displacement → search backward for last bearish candle
        if bull_disp >= threshold:
            for j in range(i, max(i - lookback, -1), -1):
                if j in seen_obs:
                    continue
                c = df.iloc[j]
                if c["close"] < c["open"]:   # bearish candle = last sell before buy
                    conf = min(1.0, bull_disp / (threshold * 2))
                    lo, hi = c["low"], c["high"]
                    results.append(OrderBlock(
                        timestamp            = c["timestamp"],
                        confidence           = round(conf, 3),
                        forming_bars         = [j, i + 1],
                        timeframe            = timeframe,
                        direction            = Direction.BULL,
                        high                 = hi,
                        low                  = lo,
                        midpoint             = (hi + lo) / 2,
                        displacement_points  = round(bull_disp, 4),
                    ))
                    seen_obs.add(j)
                    break

        # Bearish displacement → search backward for last bullish candle
        if bear_disp >= threshold:
            for j in range(i, max(i - lookback, -1), -1):
                if j in seen_obs:
                    continue
                c = df.iloc[j]
                if c["close"] > c["open"]:   # bullish candle = last buy before sell
                    conf = min(1.0, bear_disp / (threshold * 2))
                    lo, hi = c["low"], c["high"]
                    results.append(OrderBlock(
                        timestamp            = c["timestamp"],
                        confidence           = round(conf, 3),
                        forming_bars         = [j, i + 1],
                        timeframe            = timeframe,
                        direction            = Direction.BEAR,
                        high                 = hi,
                        low                  = lo,
                        midpoint             = (hi + lo) / 2,
                        displacement_points  = round(bear_disp, 4),
                    ))
                    seen_obs.add(j)
                    break

    results.sort(key=lambda x: x.timestamp)
    return results


def update_ob_status(obs: list[OrderBlock], df: pd.DataFrame) -> list[OrderBlock]:
    """Mark OBs as mitigated when price closes through the OB body."""
    for ob in obs:
        for i in range(len(df)):
            bar = df.iloc[i]
            if bar["timestamp"] <= ob.timestamp:
                continue
            if ob.direction == Direction.BULL and bar["close"] < ob.low:
                ob.status = OBStatus.MITIGATED
                break
            if ob.direction == Direction.BEAR and bar["close"] > ob.high:
                ob.status = OBStatus.MITIGATED
                break
    return obs
