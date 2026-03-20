"""
Deterministic data feed utilities.

This module is intentionally simple: load OHLC data from disk and
align it to fixed 27-minute boundaries to prevent drift.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Optional

import pandas as pd


def load_ohlc_csv(path: str) -> pd.DataFrame:
    """
    Load OHLC data from a CSV file with a `timestamp` column.

    Returns a DataFrame sorted by timestamp.
    """
    df = pd.read_csv(path, parse_dates=["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    return df


def align_27min_bars(
    df: pd.DataFrame,
    timestamp_col: str = "timestamp",
    tz: Optional[str] = None,
) -> pd.DataFrame:
    """
    Align timestamps to strict 27-minute boundaries.

    This reduces timing drift and makes downstream calculations deterministic.
    """
    data = df.copy()
    if tz:
        data[timestamp_col] = data[timestamp_col].dt.tz_convert(tz)

    # Floor to the nearest 27-minute boundary
    delta = timedelta(minutes=27)
    data[timestamp_col] = data[timestamp_col].dt.floor(delta)

    # Group by the aligned timestamp and aggregate OHLC
    grouped = data.groupby(timestamp_col, as_index=False)
    aligned = grouped.agg(
        {
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
        }
    )
    return aligned.sort_values(timestamp_col).reset_index(drop=True)
