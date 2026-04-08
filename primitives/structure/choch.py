"""
Change of Character (CHoCH) detection.

CHoCH = the FIRST break of structure in the OPPOSING direction after a trend leg.
Signals a potential reversal — not confirmation, but the first warning.

Requires trend-state tracking:
  - In a downtrend (series of lower highs + lower lows): bullish CHoCH = close above a prior swing HIGH
  - In an uptrend (series of higher highs + higher lows): bearish CHoCH = close below a prior swing LOW
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.structure.swing import SwingPoint, detect_swings


@dataclass
class CHoCH(Detection):
    """A confirmed Change of Character."""
    direction:       Direction    # Direction of the NEW potential trend (BULL = upside CHoCH)
    broken_level:    float
    break_bar:       int
    prior_swing:     SwingPoint
    prior_trend_leg: Direction    # The trend that just ended


def _classify_trend(swings: list[SwingPoint], min_swings: int) -> Optional[Direction]:
    """
    Determine current trend direction from a sequence of swing points.

    Returns BULL if higher-highs + higher-lows, BEAR if lower-highs + lower-lows,
    None if insufficient data or mixed.
    """
    if len(swings) < min_swings:
        return None

    # Separate highs and lows
    highs = [s for s in swings if s.is_high]
    lows  = [s for s in swings if s.is_low]

    if len(highs) < 2 or len(lows) < 2:
        return None

    recent_highs = highs[-2:]
    recent_lows  = lows[-2:]

    hh = recent_highs[1].price > recent_highs[0].price  # higher high
    hl = recent_lows[1].price  > recent_lows[0].price   # higher low
    lh = recent_highs[1].price < recent_highs[0].price  # lower high
    ll = recent_lows[1].price  < recent_lows[0].price   # lower low

    if hh and hl:
        return Direction.BULL
    if lh and ll:
        return Direction.BEAR
    return None


def detect_choch(
    df: pd.DataFrame,
    confirmation_bars: int = 3,
    min_trend_swings: int = 4,
    require_body_close: bool = True,
    timeframe: str = "unknown",
) -> list[CHoCH]:
    """
    Detect Changes of Character.

    Args:
        df:                  OHLC DataFrame.
        confirmation_bars:   Bars to confirm swing points.
        min_trend_swings:    Minimum swing points needed to establish a trend
                             before a CHoCH is valid.
        require_body_close:  Body must close through, not just wick.
        timeframe:           Label for outputs.

    Returns:
        List of CHoCH detections.
    """
    validate_ohlc(df)
    swings = detect_swings(df, confirmation_bars, timeframe)
    if len(swings) < min_trend_swings:
        return []

    results: list[CHoCH] = []
    choch_bars: set[int] = set()  # prevent duplicate CHoCH at same bar

    for idx, swing in enumerate(swings):
        # Build context from swings seen so far (up to this swing)
        context = swings[:idx + 1]
        trend = _classify_trend(context, min_trend_swings)
        if trend is None:
            continue

        si          = swing.bar_index
        confirm_idx = si + confirmation_bars + 1
        if confirm_idx >= len(df):
            continue

        for j in range(confirm_idx, len(df)):
            if j in choch_bars:
                continue

            bar = df.iloc[j]
            price_ref = bar["close"] if require_body_close else (
                bar["high"] if swing.is_high else bar["low"]
            )

            # Bullish CHoCH: in a DOWNTREND, price closes ABOVE a prior swing HIGH
            if trend == Direction.BEAR and swing.is_high and price_ref > swing.price:
                gap = price_ref - swing.price
                avg_range = (df["high"] - df["low"]).mean()
                confidence = min(1.0, gap / avg_range) if avg_range > 0 else 0.5

                results.append(CHoCH(
                    timestamp       = bar["timestamp"],
                    confidence      = round(confidence, 3),
                    forming_bars    = [si, j],
                    timeframe       = timeframe,
                    direction       = Direction.BULL,
                    broken_level    = swing.price,
                    break_bar       = j,
                    prior_swing     = swing,
                    prior_trend_leg = Direction.BEAR,
                ))
                choch_bars.add(j)
                break

            # Bearish CHoCH: in an UPTREND, price closes BELOW a prior swing LOW
            if trend == Direction.BULL and swing.is_low and price_ref < swing.price:
                gap = swing.price - price_ref
                avg_range = (df["high"] - df["low"]).mean()
                confidence = min(1.0, gap / avg_range) if avg_range > 0 else 0.5

                results.append(CHoCH(
                    timestamp       = bar["timestamp"],
                    confidence      = round(confidence, 3),
                    forming_bars    = [si, j],
                    timeframe       = timeframe,
                    direction       = Direction.BEAR,
                    broken_level    = swing.price,
                    break_bar       = j,
                    prior_swing     = swing,
                    prior_trend_leg = Direction.BULL,
                ))
                choch_bars.add(j)
                break

    results.sort(key=lambda x: x.timestamp)
    return results
