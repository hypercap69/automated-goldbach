"""
Goldbach Swing detection (Proprietary).

A Goldbach Swing is a swing high/low that forms at a valid Goldbach or
Consequent Encroachment time. These are considered higher-priority institutional
swing levels compared to generic swing points.

Priority system (P1 highest):
  P1: Exact minute = 35 (±1) AND price is at a GB/CE percentage level
  P2: Hour + minute = 35 (±1)
  P3: |minute - hour| = 35 (±1)
  P4: Any GB/CE time (catch-all)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.structure.swing import SwingPoint, detect_swings

# Import from existing goldbach_time module in src/
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))
from goldbach_time import is_gb_or_ce_time


class GBPriority(Enum):
    P1 = 1   # Strongest
    P2 = 2
    P3 = 3
    P4 = 4   # Weakest valid


@dataclass
class GoldbachSwing(Detection):
    """A swing point occurring at a Goldbach or CE time."""
    direction:    Direction
    price:        float
    gb_time_type: str         # 'gb' or 'ce'
    gb_value:     int         # matched GB/CE value
    gb_rule:      str         # 'exact', 'sum', 'diff'
    priority:     GBPriority
    swing:        SwingPoint  # underlying swing detection


def _get_priority(rule: str, minute: int) -> GBPriority:
    """Assign priority based on the Goldbach time rule matched."""
    if rule == "exact" and abs(minute - 35) <= 1:
        return GBPriority.P1
    elif rule == "sum":
        return GBPriority.P2
    elif rule == "diff":
        return GBPriority.P3
    else:
        return GBPriority.P4


def detect_goldbach_swings(
    df: pd.DataFrame,
    confirmation_bars: int = 2,
    timeframe: str = "unknown",
) -> list[GoldbachSwing]:
    """
    Detect Goldbach Swing highs and lows.

    Only swing points occurring at GB or CE times are returned.

    Args:
        df:                OHLC DataFrame with timezone-aware or naive timestamps.
                           Hour/minute are read directly (assumed Zurich time).
        confirmation_bars: Bars on each side to confirm the swing.
        timeframe:         Label for outputs.

    Returns:
        List of GoldbachSwing detections sorted by priority then chronologically.
    """
    validate_ohlc(df)
    swings = detect_swings(df, confirmation_bars, timeframe)
    results: list[GoldbachSwing] = []

    for swing in swings:
        ts = swing.timestamp
        valid, time_type, gb_value, rule, _ = is_gb_or_ce_time(ts.hour, ts.minute)

        if not valid:
            continue

        priority = _get_priority(rule, ts.minute)

        # Confidence boost based on priority
        priority_boost = {GBPriority.P1: 0.2, GBPriority.P2: 0.1,
                          GBPriority.P3: 0.05, GBPriority.P4: 0.0}[priority]
        confidence = round(min(1.0, swing.confidence + priority_boost), 3)

        results.append(GoldbachSwing(
            timestamp    = swing.timestamp,
            confidence   = confidence,
            forming_bars = swing.forming_bars,
            timeframe    = timeframe,
            direction    = swing.direction,
            price        = swing.price,
            gb_time_type = time_type,
            gb_value     = gb_value,
            gb_rule      = rule,
            priority     = priority,
            swing        = swing,
        ))

    results.sort(key=lambda x: (x.priority.value, x.timestamp))
    return results
