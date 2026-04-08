"""
Base types for the SMC Primitives Library.

Every primitive is a pure function: (DataFrame, params) -> list[Detection]
Every Detection carries: timestamp, confidence, forming_bars, timeframe.
"""

from __future__ import annotations

from dataclasses import dataclass, field, KW_ONLY
from datetime import datetime
from enum import Enum
from typing import Optional

import pandas as pd


# ── Shared enums ──────────────────────────────────────────────────────────────

class Direction(Enum):
    BULL = "bull"
    BEAR = "bear"


class Status(Enum):
    ACTIVE      = "active"
    MITIGATED   = "mitigated"
    TESTED      = "tested"       # touched but not broken through
    INVALIDATED = "invalidated"


class Timeframe(Enum):
    M1   = "1m"
    M3   = "3m"
    M5   = "5m"
    M15  = "15m"
    M27  = "27m"
    M30  = "30m"
    H1   = "1h"
    H4   = "4h"
    D1   = "1d"
    W1   = "1w"


# ── Base detection ─────────────────────────────────────────────────────────────

@dataclass
class Detection:
    """
    Base class for all primitive detections.

    Attributes:
        timestamp:    When the pattern *completed* (bar close that confirmed it).
        confidence:   Quality score 0.0–1.0. Higher = cleaner pattern.
        forming_bars: Integer indices (iloc) of the bars that created this pattern.
        timeframe:    Timeframe string on which the pattern was detected.
    """
    timestamp:    datetime
    confidence:   float
    forming_bars: list[int]
    _:            KW_ONLY
    timeframe:    str = "unknown"

    def __post_init__(self) -> None:
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError(f"confidence must be 0.0–1.0, got {self.confidence}")


# ── DataFrame contract ─────────────────────────────────────────────────────────

REQUIRED_COLUMNS = {"open", "high", "low", "close", "timestamp"}


def validate_ohlc(df: pd.DataFrame) -> None:
    """Raise ValueError if df is missing required OHLC columns."""
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"DataFrame missing required columns: {missing}")
    if len(df) == 0:
        raise ValueError("DataFrame is empty")
