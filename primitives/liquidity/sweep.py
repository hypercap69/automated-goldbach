"""
Liquidity Sweep detection.

A sweep occurs when price moves beyond a liquidity level (BSL/SSL or EQH/EQL)
and then reverses. Smart money takes out retail stops, then moves in the real
direction.

Key parameter: max_dwell_bars — if price stays beyond the level too long,
it's a breakout, not a sweep.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Union

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.liquidity.levels import LiquidityLevel, EqualLevel, detect_liquidity_levels, detect_equal_levels

LiquiditySource = Union[LiquidityLevel, EqualLevel]


class ReversalType(Enum):
    WICK       = "wick"        # wick swept the level, body stayed inside
    BODY_CLOSE = "body_close"  # body closed through then reversed


@dataclass
class LiquiditySweep(Detection):
    """Price swept a liquidity level then reversed."""
    direction:        Direction       # direction of the SWEEP (not the reversal)
    level_swept:      float           # price level that was swept
    sweep_bar:        int             # iloc of the sweep candle
    penetration:      float           # how far price went beyond the level (ticks)
    reversal_type:    ReversalType
    source_level:     LiquiditySource


def detect_liquidity_sweeps(
    df: pd.DataFrame,
    confirmation_bars: int = 3,
    cluster_tolerance: float = 0.0,
    min_penetration: float = 0.0,    # 0 = auto (0.1× avg range)
    max_dwell_bars: int = 3,
    timeframe: str = "unknown",
) -> list[LiquiditySweep]:
    """
    Detect Liquidity Sweeps.

    Args:
        df:                  OHLC DataFrame.
        confirmation_bars:   For swing/level detection.
        cluster_tolerance:   For level detection.
        min_penetration:     Minimum ticks beyond the level to qualify.
        max_dwell_bars:      Max bars price can stay beyond the level before it's
                             considered a breakout rather than a sweep.
        timeframe:           Label for outputs.

    Returns:
        List of LiquiditySweep detections.
    """
    validate_ohlc(df)

    avg_range = (df["high"] - df["low"]).mean()
    min_pen = min_penetration if min_penetration > 0 else avg_range * 0.1

    levels: list[LiquiditySource] = []
    levels.extend(detect_liquidity_levels(df, confirmation_bars, cluster_tolerance, 2, timeframe))
    levels.extend(detect_equal_levels(df, confirmation_bars, 0.0, 2, timeframe))

    results: list[LiquiditySweep] = []

    for level in levels:
        lvl_price  = level.price_level
        lvl_formed = level.timestamp

        # Only look at bars AFTER the level was formed
        for i in range(len(df)):
            bar = df.iloc[i]
            if bar["timestamp"] <= lvl_formed:
                continue

            # BSL sweep: bar wicks above the level
            if level.direction == Direction.BEAR:
                penetration = bar["high"] - lvl_price
                if penetration < min_pen:
                    continue

                # Wick sweep: closed below (body didn't confirm above)
                if bar["close"] < lvl_price:
                    results.append(LiquiditySweep(
                        timestamp     = bar["timestamp"],
                        confidence    = round(min(1.0, penetration / avg_range), 3),
                        forming_bars  = [i],
                        timeframe     = timeframe,
                        direction     = Direction.BEAR,
                        level_swept   = lvl_price,
                        sweep_bar     = i,
                        penetration   = round(penetration, 4),
                        reversal_type = ReversalType.WICK,
                        source_level  = level,
                    ))
                    break

                # Body close sweep: closed above but reverses within dwell bars
                elif bar["close"] > lvl_price:
                    # Check if price reverses in next max_dwell_bars
                    for k in range(i + 1, min(i + max_dwell_bars + 1, len(df))):
                        future = df.iloc[k]
                        if future["close"] < lvl_price:
                            results.append(LiquiditySweep(
                                timestamp     = future["timestamp"],
                                confidence    = round(min(1.0, penetration / avg_range) * 0.8, 3),
                                forming_bars  = [i, k],
                                timeframe     = timeframe,
                                direction     = Direction.BEAR,
                                level_swept   = lvl_price,
                                sweep_bar     = i,
                                penetration   = round(penetration, 4),
                                reversal_type = ReversalType.BODY_CLOSE,
                                source_level  = level,
                            ))
                            break
                    break

            # SSL sweep: bar wicks below the level
            else:
                penetration = lvl_price - bar["low"]
                if penetration < min_pen:
                    continue

                if bar["close"] > lvl_price:
                    results.append(LiquiditySweep(
                        timestamp     = bar["timestamp"],
                        confidence    = round(min(1.0, penetration / avg_range), 3),
                        forming_bars  = [i],
                        timeframe     = timeframe,
                        direction     = Direction.BULL,
                        level_swept   = lvl_price,
                        sweep_bar     = i,
                        penetration   = round(penetration, 4),
                        reversal_type = ReversalType.WICK,
                        source_level  = level,
                    ))
                    break

                elif bar["close"] < lvl_price:
                    for k in range(i + 1, min(i + max_dwell_bars + 1, len(df))):
                        future = df.iloc[k]
                        if future["close"] > lvl_price:
                            results.append(LiquiditySweep(
                                timestamp     = future["timestamp"],
                                confidence    = round(min(1.0, penetration / avg_range) * 0.8, 3),
                                forming_bars  = [i, k],
                                timeframe     = timeframe,
                                direction     = Direction.BULL,
                                level_swept   = lvl_price,
                                sweep_bar     = i,
                                penetration   = round(penetration, 4),
                                reversal_type = ReversalType.BODY_CLOSE,
                                source_level  = level,
                            ))
                            break
                    break

    results.sort(key=lambda x: x.timestamp)
    return results
