"""
Silver Bullet window detection.

Three 1-hour windows where FVGs formed during the window have higher probability.
Entry model: FVG forms during window → wait for price to return to CE → enter.

Windows (ET):
  03:00 - 04:00  London Silver Bullet
  10:00 - 11:00  NY AM Silver Bullet
  14:00 - 15:00  NY PM Silver Bullet
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Optional
from zoneinfo import ZoneInfo

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.pd_arrays.fvg import FVG, detect_fvg

ET = ZoneInfo("America/New_York")

SILVER_BULLET_WINDOWS: list[tuple[str, int, int, int, int]] = [
    ("london",  3,  0,  4, 0),
    ("ny_am",  10,  0, 11, 0),
    ("ny_pm",  14,  0, 15, 0),
]


@dataclass
class SilverBullet(Detection):
    """An FVG formed during a Silver Bullet window — high-probability entry."""
    window:          str
    fvg:             FVG
    entry_level_ce:  float    # CE of the FVG = precision entry


def detect_silver_bullets(
    df: pd.DataFrame,
    min_gap_points: float = 2.0,
    timeframe: str = "unknown",
) -> list[SilverBullet]:
    """
    Detect Silver Bullet setups.

    Finds all FVGs where the middle candle (bar[i]) falls inside a Silver
    Bullet window. Each such FVG becomes a Silver Bullet setup.

    Args:
        df:              OHLC DataFrame with timezone-aware timestamps.
        min_gap_points:  Passed to FVG detection.
        timeframe:       Label for outputs.

    Returns:
        List of SilverBullet detections.
    """
    validate_ohlc(df)
    fvgs = detect_fvg(df, min_gap_points, timeframe)
    results: list[SilverBullet] = []

    for fvg in fvgs:
        ts = fvg.timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=ET)
        else:
            ts = ts.astimezone(ET)
        t = ts.time()

        for window_name, sh, sm, eh, em in SILVER_BULLET_WINDOWS:
            start = time(sh, sm)
            end   = time(eh, em)
            if start <= t < end:
                results.append(SilverBullet(
                    timestamp       = fvg.timestamp,
                    confidence      = round(min(1.0, fvg.confidence + 0.15), 3),
                    forming_bars    = fvg.forming_bars,
                    timeframe       = timeframe,
                    window          = window_name,
                    fvg             = fvg,
                    entry_level_ce  = fvg.midpoint,
                ))
                break

    results.sort(key=lambda x: x.timestamp)
    return results
