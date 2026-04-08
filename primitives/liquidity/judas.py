"""
Judas Swing detection.

The Judas Swing is the initial move at session open that goes in the WRONG
direction to grab liquidity before the real move. Price sweeps the prior
session's high or low, then reverses.

Detection approach (mechanical):
  1. Identify the prior session's high and low.
  2. In the first N minutes of the new session, detect a sweep of that level.
  3. If price reverses within M bars, it's a Judas Swing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Optional

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc


# Session open windows where Judas Swings commonly occur (ET times)
JUDAS_SESSIONS = {
    "london":  {"open_hour": 2,  "open_minute": 0,  "window_minutes": 60},
    "ny_am":   {"open_hour": 9,  "open_minute": 30, "window_minutes": 30},
}


@dataclass
class JudasSwing(Detection):
    """A fake session-open move that sweeps prior-session liquidity."""
    session:        str           # 'london' or 'ny_am'
    fake_direction: Direction     # direction of the fake move
    real_direction: Direction     # direction of the real move (opposite)
    sweep_level:    float         # level that was swept
    sweep_bar:      int           # bar of the sweep
    reversal_bar:   int           # bar where real direction was confirmed
    prior_session_high: float
    prior_session_low:  float


def _get_prior_session_range(
    df: pd.DataFrame,
    current_session_start: datetime,
) -> tuple[Optional[float], Optional[float]]:
    """Get high and low from prior session bars."""
    prior = df[df["timestamp"] < current_session_start]
    if len(prior) == 0:
        return None, None
    return prior["high"].max(), prior["low"].min()


def detect_judas_swings(
    df: pd.DataFrame,
    session: str = "ny_am",
    window_minutes: int = 30,
    max_reversal_bars: int = 6,
    min_penetration: float = 0.0,   # 0 = auto
    timeframe: str = "unknown",
) -> list[JudasSwing]:
    """
    Detect Judas Swings at session open.

    Args:
        df:                  OHLC DataFrame with 'timestamp' column.
        session:             'london' or 'ny_am'.
        window_minutes:      How long after open to watch for the fake move.
        max_reversal_bars:   How quickly the reversal must happen.
        min_penetration:     Minimum sweep of the prior level.
        timeframe:           Label for outputs.

    Returns:
        List of JudasSwing detections.
    """
    validate_ohlc(df)
    if session not in JUDAS_SESSIONS:
        raise ValueError(f"Unknown session '{session}'. Valid: {list(JUDAS_SESSIONS.keys())}")

    config     = JUDAS_SESSIONS[session]
    open_h     = config["open_hour"]
    open_m     = config["open_minute"]

    avg_range = (df["high"] - df["low"]).mean()
    min_pen   = min_penetration if min_penetration > 0 else avg_range * 0.3

    results: list[JudasSwing] = []

    # Group by date to find each session open
    df_copy = df.copy()
    df_copy["_date"] = df_copy["timestamp"].dt.date

    for date, day_df in df_copy.groupby("_date"):
        day_df = day_df.reset_index(drop=True)

        # Find session open bar
        open_bars = day_df[
            (day_df["timestamp"].dt.hour == open_h) &
            (day_df["timestamp"].dt.minute == open_m)
        ]
        if len(open_bars) == 0:
            continue

        open_bar_idx = open_bars.index[0]
        open_ts      = day_df.iloc[open_bar_idx]["timestamp"]

        # Get prior session range
        prior_high, prior_low = _get_prior_session_range(df_copy, open_ts)
        if prior_high is None:
            continue

        # Watch only the first window_minutes after open
        window_end = open_ts + pd.Timedelta(minutes=window_minutes)
        window = day_df[
            (day_df["timestamp"] >= open_ts) &
            (day_df["timestamp"] < window_end)
        ]

        for i in range(len(window)):
            bar = window.iloc[i]
            bar_i = window.index[i]

            # Fake high sweep: price goes above prior high then reverses
            if bar["high"] > prior_high + min_pen:
                # Look for reversal within max_reversal_bars
                for k in range(i + 1, min(i + max_reversal_bars + 1, len(window))):
                    future = window.iloc[k]
                    if future["close"] < prior_high:
                        conf = round(min(1.0, (bar["high"] - prior_high) / avg_range), 3)
                        results.append(JudasSwing(
                            timestamp          = future["timestamp"],
                            confidence         = conf,
                            forming_bars       = [bar_i, window.index[k]],
                            timeframe          = timeframe,
                            session            = session,
                            fake_direction     = Direction.BEAR,
                            real_direction     = Direction.BULL,
                            sweep_level        = prior_high,
                            sweep_bar          = bar_i,
                            reversal_bar       = window.index[k],
                            prior_session_high = prior_high,
                            prior_session_low  = prior_low,
                        ))
                        break
                break

            # Fake low sweep: price goes below prior low then reverses
            if bar["low"] < prior_low - min_pen:
                for k in range(i + 1, min(i + max_reversal_bars + 1, len(window))):
                    future = window.iloc[k]
                    if future["close"] > prior_low:
                        conf = round(min(1.0, (prior_low - bar["low"]) / avg_range), 3)
                        results.append(JudasSwing(
                            timestamp          = future["timestamp"],
                            confidence         = conf,
                            forming_bars       = [bar_i, window.index[k]],
                            timeframe          = timeframe,
                            session            = session,
                            fake_direction     = Direction.BULL,
                            real_direction     = Direction.BEAR,
                            sweep_level        = prior_low,
                            sweep_bar          = bar_i,
                            reversal_bar       = window.index[k],
                            prior_session_high = prior_high,
                            prior_session_low  = prior_low,
                        ))
                        break
                break

    results.sort(key=lambda x: x.timestamp)
    return results
