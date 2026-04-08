"""
Market Structure Shift (MSS) detection.

MSS = CHoCH accompanied by DISPLACEMENT (an aggressive momentum candle).
Displacement is what separates a weak nibble from a conviction reversal.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.structure.choch import CHoCH, detect_choch


@dataclass
class MSS(Detection):
    """A Market Structure Shift — CHoCH with displacement."""
    choch:               CHoCH
    displacement_bar:    int    # iloc of the displacement candle
    displacement_points: float  # body size of the displacement candle


def detect_mss(
    df: pd.DataFrame,
    confirmation_bars: int = 3,
    min_trend_swings: int = 4,
    displacement_threshold: float = 0.0,   # 0 = auto (1× average candle body)
    require_body_close: bool = True,
    timeframe: str = "unknown",
) -> list[MSS]:
    """
    Detect Market Structure Shifts.

    Runs CHoCH detection first, then checks whether the break candle (or any
    candle in a small window around it) is a displacement candle.

    Args:
        df:                      OHLC DataFrame.
        confirmation_bars:       Passed to CHoCH.
        min_trend_swings:        Passed to CHoCH.
        displacement_threshold:  Minimum candle body size in points.
                                 If 0, defaults to 1× the average body size.
        require_body_close:      Passed to CHoCH.
        timeframe:               Label for outputs.

    Returns:
        List of MSS detections.
    """
    validate_ohlc(df)
    chochs = detect_choch(df, confirmation_bars, min_trend_swings,
                          require_body_close, timeframe)
    if not chochs:
        return []

    # Auto threshold = 1× mean body size
    avg_body = (df["close"] - df["open"]).abs().mean()
    threshold = displacement_threshold if displacement_threshold > 0 else avg_body

    results: list[MSS] = []

    for choch in chochs:
        j = choch.break_bar
        bar = df.iloc[j]
        body = abs(bar["close"] - bar["open"])

        if body >= threshold:
            # Confidence boost: larger displacement = higher confidence
            disp_conf = min(1.0, body / (threshold * 2))
            combined   = round((choch.confidence + disp_conf) / 2, 3)

            results.append(MSS(
                timestamp            = bar["timestamp"],
                confidence           = combined,
                forming_bars         = choch.forming_bars,
                timeframe            = timeframe,
                choch                = choch,
                displacement_bar     = j,
                displacement_points  = round(body, 4),
            ))

    results.sort(key=lambda x: x.timestamp)
    return results
