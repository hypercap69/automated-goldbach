"""
Kill Zone detection.

High-probability trading windows aligned with institutional session times.
All times in US/Eastern (ET). Returns whether the given timestamp is inside
a named kill zone.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Optional
from zoneinfo import ZoneInfo

import pandas as pd

from primitives.base import Detection, validate_ohlc

ET = ZoneInfo("America/New_York")

# Session windows (ET). Tuple: (start_hour, start_min, end_hour, end_min)
KILL_ZONES: dict[str, dict] = {
    "asia":    {"core": (20, 0,  0,  0), "extended": (18, 0,  2,  0)},
    "london":  {"core": ( 2, 0,  5,  0), "extended": ( 2, 0,  7,  0)},
    "ny_am":   {"core": ( 9,30, 12,  0), "extended": ( 8,30, 12,  0)},
    "ny_pm":   {"core": (13,30, 16,  0), "extended": (13, 0, 16, 30)},
}


@dataclass
class KillZone(Detection):
    """Active or inactive kill zone at a given timestamp."""
    session:     str
    start:       time
    end:         time
    is_active:   bool
    use_extended: bool


def _time_in_window(t: time, start_h: int, start_m: int, end_h: int, end_m: int) -> bool:
    """Check if time t falls in [start, end). Handles cross-midnight windows."""
    start = time(start_h, start_m)
    end   = time(end_h,   end_m)
    if start <= end:
        return start <= t < end
    # Wraps midnight
    return t >= start or t < end


def get_kill_zone_status(
    dt: datetime,
    session: str = "ny_am",
    use_extended: bool = False,
) -> KillZone:
    """
    Check if a datetime falls inside a named kill zone.

    Args:
        dt:            Datetime to check (will be converted to ET).
        session:       Kill zone name.
        use_extended:  Use extended session window vs core.

    Returns:
        KillZone with is_active flag.
    """
    if session not in KILL_ZONES:
        raise ValueError(f"Unknown session '{session}'. Valid: {list(KILL_ZONES.keys())}")

    # Ensure ET timezone
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ET)
    else:
        dt = dt.astimezone(ET)

    key = "extended" if use_extended else "core"
    sh, sm, eh, em = KILL_ZONES[session][key]

    t         = dt.time()
    is_active = _time_in_window(t, sh, sm, eh, em)

    return KillZone(
        timestamp    = dt,
        confidence   = 1.0 if is_active else 0.0,
        forming_bars = [],
        timeframe    = "session",
        session      = session,
        start        = time(sh, sm),
        end          = time(eh, em),
        is_active    = is_active,
        use_extended = use_extended,
    )


def detect_kill_zone_bars(
    df: pd.DataFrame,
    session: str = "ny_am",
    use_extended: bool = False,
    timeframe: str = "unknown",
) -> list[KillZone]:
    """
    Return a KillZone detection for every bar that falls inside the session window.

    Args:
        df:            OHLC DataFrame with 'timestamp' column.
        session:       Kill zone to check.
        use_extended:  Use extended window.
        timeframe:     Label for outputs.

    Returns:
        List of KillZone detections (one per active bar).
    """
    validate_ohlc(df)
    results = []
    for i in range(len(df)):
        bar = df.iloc[i]
        kz  = get_kill_zone_status(bar["timestamp"], session, use_extended)
        if kz.is_active:
            kz.forming_bars = [i]
            kz.timeframe    = timeframe
            results.append(kz)
    return results
