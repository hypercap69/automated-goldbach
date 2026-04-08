"""
Optimal Trade Entry (OTE) zone detection.

The 62% - 79% retracement of a displacement / impulse leg.
ICT's sweet spot for entries. Often coincides with an OB or FVG within the zone.

Fibonacci levels used: 0.618, 0.705, 0.79
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc


@dataclass
class OTE(Detection):
    """Optimal Trade Entry retracement zone."""
    direction:  Direction     # direction of the SETUP (leg direction = reversal direction)
    zone_high:  float
    zone_low:   float
    fib_618:    float
    fib_705:    float
    fib_79:     float
    leg_high:   float
    leg_low:    float


def compute_ote(
    leg_high: float,
    leg_low: float,
    direction: Direction,
    timestamp,
    forming_bars: list[int],
    timeframe: str = "unknown",
) -> OTE:
    """
    Compute the OTE zone for a given price leg.

    For a BULLISH leg (leg moved up, now retracing):
        OTE = 62%–79% retracement FROM the high (below).
    For a BEARISH leg (leg moved down, now retracing):
        OTE = 62%–79% retracement FROM the low (above).

    Args:
        leg_high:    High of the impulse/displacement leg.
        leg_low:     Low of the impulse/displacement leg.
        direction:   Direction of the original leg (BULL = leg went up).
        timestamp:   Timestamp to associate with the detection.
        forming_bars: Bar indices of the leg.
        timeframe:   Label.

    Returns:
        OTE detection.
    """
    rng = leg_high - leg_low

    if direction == Direction.BULL:
        # Retracement down from the high
        fib_618 = leg_high - rng * 0.618
        fib_705 = leg_high - rng * 0.705
        fib_79  = leg_high - rng * 0.79
        zone_low  = fib_79
        zone_high = fib_618
    else:
        # Retracement up from the low
        fib_618 = leg_low + rng * 0.618
        fib_705 = leg_low + rng * 0.705
        fib_79  = leg_low + rng * 0.79
        zone_low  = fib_618
        zone_high = fib_79

    return OTE(
        timestamp    = timestamp,
        confidence   = 0.75,   # OTE is a zone, not a precise signal
        forming_bars = forming_bars,
        timeframe    = timeframe,
        direction    = direction,
        zone_high    = round(zone_high, 4),
        zone_low     = round(zone_low,  4),
        fib_618      = round(fib_618,   4),
        fib_705      = round(fib_705,   4),
        fib_79       = round(fib_79,    4),
        leg_high     = leg_high,
        leg_low      = leg_low,
    )


def detect_ote_zones(
    df: pd.DataFrame,
    min_leg_atr_multiplier: float = 1.5,  # leg must be >= N × avg ATR
    confirmation_bars: int = 3,
    timeframe: str = "unknown",
) -> list[OTE]:
    """
    Auto-detect OTE zones by finding significant displacement legs.

    A leg is defined as a run from a swing low to a swing high (bullish leg)
    or swing high to swing low (bearish leg) of sufficient magnitude.

    Args:
        df:                       OHLC DataFrame.
        min_leg_atr_multiplier:   Minimum leg size relative to ATR.
        confirmation_bars:        For swing detection.
        timeframe:                Label.

    Returns:
        List of OTE zones.
    """
    validate_ohlc(df)
    from primitives.structure.swing import detect_swings

    avg_atr = (df["high"] - df["low"]).rolling(14).mean().mean()
    min_leg = avg_atr * min_leg_atr_multiplier

    swings = detect_swings(df, confirmation_bars, timeframe)
    results: list[OTE] = []

    for i in range(1, len(swings)):
        prev = swings[i - 1]
        curr = swings[i]

        # Bullish leg: swing low → swing high
        if prev.is_low and curr.is_high:
            leg_size = curr.price - prev.price
            if leg_size >= min_leg:
                results.append(compute_ote(
                    leg_high     = curr.price,
                    leg_low      = prev.price,
                    direction    = Direction.BULL,
                    timestamp    = curr.timestamp,
                    forming_bars = [prev.bar_index, curr.bar_index],
                    timeframe    = timeframe,
                ))

        # Bearish leg: swing high → swing low
        elif prev.is_high and curr.is_low:
            leg_size = prev.price - curr.price
            if leg_size >= min_leg:
                results.append(compute_ote(
                    leg_high     = prev.price,
                    leg_low      = curr.price,
                    direction    = Direction.BEAR,
                    timestamp    = curr.timestamp,
                    forming_bars = [prev.bar_index, curr.bar_index],
                    timeframe    = timeframe,
                ))

    results.sort(key=lambda x: x.timestamp)
    return results
