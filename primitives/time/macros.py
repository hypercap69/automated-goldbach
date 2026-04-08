"""
ICT Macro window detection.

Specific :50/:10 micro-windows where price often makes significant moves.
All times in ET.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from zoneinfo import ZoneInfo

import pandas as pd

from primitives.base import Detection, validate_ohlc

ET = ZoneInfo("America/New_York")

# (name, start_hour, start_min, end_hour, end_min)
ICT_MACROS: list[tuple[str, int, int, int, int]] = [
    ("london_open",      2, 33,  3,  0),
    ("london_cont",      4,  3,  4, 30),
    ("ny_am_open",       9, 50, 10, 10),
    ("ny_am_mid",       10, 50, 11, 10),
    ("ny_am_close",     11, 50, 12, 10),
    ("ny_pm_open",      13, 10, 13, 40),
    ("ny_pm_close",     15, 15, 15, 45),
]


@dataclass
class ICTMacro(Detection):
    """An active ICT macro window."""
    window_name: str
    start:       time
    end:         time
    is_active:   bool


def get_macro_status(dt: datetime) -> list[ICTMacro]:
    """
    Return all macro windows that are active at the given datetime.

    Args:
        dt: Datetime (converted to ET internally).

    Returns:
        List of active ICTMacro objects (usually 0 or 1).
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ET)
    else:
        dt = dt.astimezone(ET)

    t = dt.time()
    results = []

    for name, sh, sm, eh, em in ICT_MACROS:
        start = time(sh, sm)
        end   = time(eh, em)
        active = start <= t < end

        results.append(ICTMacro(
            timestamp    = dt,
            confidence   = 1.0 if active else 0.0,
            forming_bars = [],
            timeframe    = "session",
            window_name  = name,
            start        = start,
            end          = end,
            is_active    = active,
        ))

    return [m for m in results if m.is_active]


def detect_macro_bars(
    df: pd.DataFrame,
    timeframe: str = "unknown",
) -> list[ICTMacro]:
    """
    Return a Macro detection for every bar that falls inside any macro window.

    Args:
        df:        OHLC DataFrame with 'timestamp'.
        timeframe: Label for outputs.

    Returns:
        List of ICTMacro detections.
    """
    validate_ohlc(df)
    results = []
    for i in range(len(df)):
        bar    = df.iloc[i]
        active = get_macro_status(bar["timestamp"])
        for macro in active:
            macro.forming_bars = [i]
            macro.timeframe    = timeframe
            results.append(macro)
    return results
