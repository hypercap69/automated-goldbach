"""
Break of Structure (BOS) detection.

BOS = price closes beyond a prior swing point IN THE DIRECTION of the current trend.
Confirms trend continuation. Requires trend state to distinguish from CHoCH.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.structure.swing import SwingPoint, detect_swings


@dataclass
class BOS(Detection):
    """A confirmed Break of Structure."""
    direction:    Direction    # BULL = closed above prior swing high; BEAR = closed below prior swing low
    broken_level: float        # Price level that was broken
    break_bar:    int          # iloc index of the candle that closed through the level
    prior_swing:  SwingPoint   # The swing point that was broken


def detect_bos(
    df: pd.DataFrame,
    confirmation_bars: int = 3,
    require_body_close: bool = True,
    timeframe: str = "unknown",
) -> list[BOS]:
    """
    Detect Breaks of Structure.

    A bullish BOS occurs when price closes ABOVE a prior swing HIGH while the
    trend is already bullish (i.e. a prior swing low was also broken to confirm
    the uptrend — represented here by requiring the broken swing to be a HIGH
    following a sequence that implies uptrend).

    For simplicity: we detect ALL closes beyond prior swing points and label them.
    The Combination Engine applies trend-state filtering to distinguish BOS from CHoCH.

    Args:
        df:                  OHLC DataFrame.
        confirmation_bars:   Bars used to confirm swing points.
        require_body_close:  If True, the candle body must close through; wick alone
                             does not count.
        timeframe:           Label for outputs.

    Returns:
        List of BOS detections.
    """
    validate_ohlc(df)
    swings = detect_swings(df, confirmation_bars, timeframe)
    if not swings:
        return []

    results: list[BOS] = []

    for swing in swings:
        si = swing.bar_index  # iloc of the swing candle

        # Look at all bars AFTER the swing is confirmed
        confirm_idx = si + confirmation_bars + 1
        if confirm_idx >= len(df):
            continue

        for j in range(confirm_idx, len(df)):
            bar = df.iloc[j]
            price_ref = bar["close"] if require_body_close else (
                bar["high"] if swing.is_high else bar["low"]
            )

            # Bullish BOS: close above a swing HIGH
            if swing.is_high and price_ref > swing.price:
                gap = price_ref - swing.price
                avg_range = (df["high"] - df["low"]).mean()
                confidence = min(1.0, gap / avg_range) if avg_range > 0 else 0.5

                results.append(BOS(
                    timestamp    = bar["timestamp"],
                    confidence   = round(confidence, 3),
                    forming_bars = [si, j],
                    timeframe    = timeframe,
                    direction    = Direction.BULL,
                    broken_level = swing.price,
                    break_bar    = j,
                    prior_swing  = swing,
                ))
                break  # one BOS per swing level

            # Bearish BOS: close below a swing LOW
            if swing.is_low and price_ref < swing.price:
                gap = swing.price - price_ref
                avg_range = (df["high"] - df["low"]).mean()
                confidence = min(1.0, gap / avg_range) if avg_range > 0 else 0.5

                results.append(BOS(
                    timestamp    = bar["timestamp"],
                    confidence   = round(confidence, 3),
                    forming_bars = [si, j],
                    timeframe    = timeframe,
                    direction    = Direction.BEAR,
                    broken_level = swing.price,
                    break_bar    = j,
                    prior_swing  = swing,
                ))
                break

    results.sort(key=lambda x: x.timestamp)
    return results
