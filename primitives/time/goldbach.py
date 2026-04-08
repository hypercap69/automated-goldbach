"""
Goldbach Time Filter primitive (Proprietary).

Thin wrapper around the existing src/goldbach_time.py that conforms to the
Detection interface.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from zoneinfo import ZoneInfo
import sys, os

import pandas as pd

from primitives.base import Detection, validate_ohlc

# Import existing implementation
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))
from goldbach_time import (
    is_gb_or_ce_time,
    GoldbachTime as _GoldbachTime,
    get_goldbach_times_in_range,
)

ZURICH_TZ = ZoneInfo("Europe/Zurich")


class GBPriority(Enum):
    P1 = 1
    P2 = 2
    P3 = 3
    P4 = 4


@dataclass
class GoldbachTimeDetection(Detection):
    """A bar whose timestamp matches a Goldbach or CE time."""
    time_type:   str        # 'gb' or 'ce'
    gb_value:    int        # matched GB/CE value
    rule:        str        # 'exact', 'sum', 'diff'
    priority:    GBPriority
    hour:        int
    minute:      int


def _priority_from_rule(rule: str, minute: int) -> GBPriority:
    if rule == "exact" and abs(minute - 35) <= 1:
        return GBPriority.P1
    if rule == "sum":
        return GBPriority.P2
    if rule == "diff":
        return GBPriority.P3
    return GBPriority.P4


def detect_goldbach_times(
    df: pd.DataFrame,
    timeframe: str = "unknown",
) -> list[GoldbachTimeDetection]:
    """
    Detect all bars whose timestamp falls on a Goldbach or CE time.

    Args:
        df:        OHLC DataFrame with 'timestamp' (Zurich time assumed if naive).
        timeframe: Label for outputs.

    Returns:
        List of GoldbachTimeDetection sorted by priority then chronologically.
    """
    validate_ohlc(df)
    results: list[GoldbachTimeDetection] = []

    for i in range(len(df)):
        bar = df.iloc[i]
        ts  = bar["timestamp"]

        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=ZURICH_TZ)

        valid, time_type, gb_value, rule, _ = is_gb_or_ce_time(ts.hour, ts.minute)
        if not valid:
            continue

        priority = _priority_from_rule(rule, ts.minute)
        conf     = {GBPriority.P1: 1.0, GBPriority.P2: 0.8,
                    GBPriority.P3: 0.6, GBPriority.P4: 0.4}[priority]

        results.append(GoldbachTimeDetection(
            timestamp  = bar["timestamp"],
            confidence = conf,
            forming_bars = [i],
            timeframe  = timeframe,
            time_type  = time_type,
            gb_value   = gb_value,
            rule       = rule,
            priority   = priority,
            hour       = ts.hour,
            minute     = ts.minute,
        ))

    results.sort(key=lambda x: (x.priority.value, x.timestamp))
    return results
