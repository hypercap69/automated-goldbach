"""
Mitigation Block detection.

A Mitigation Block is an UNMITIGATED Order Block from a prior price leg
that price has not yet returned to. ICT teaches that "old" unmitigated OBs
at IPDA data range boundaries (20/40/60 trading days) are high-probability.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.pd_arrays.order_block import OrderBlock, OBStatus, detect_order_blocks, update_ob_status


@dataclass
class MitigationBlock(Detection):
    """An unmitigated Order Block — a draw on liquidity for future price delivery."""
    direction: Direction
    high:      float
    low:       float
    midpoint:  float
    age_bars:  int       # How old the OB is (bars since formation)
    source_ob: OrderBlock


def detect_mitigation_blocks(
    df: pd.DataFrame,
    displacement_threshold: float = 0.0,
    ob_lookback: int = 5,
    max_lookback_bars: int = 500,
    timeframe: str = "unknown",
) -> list[MitigationBlock]:
    """
    Detect Mitigation Blocks (unmitigated OBs from prior legs).

    Args:
        df:                      OHLC DataFrame.
        displacement_threshold:  Passed to OB detection.
        ob_lookback:             Passed to OB detection.
        max_lookback_bars:       Only consider OBs formed within this many bars.
        timeframe:               Label for outputs.

    Returns:
        List of MitigationBlock detections at the current bar.
    """
    validate_ohlc(df)
    obs = detect_order_blocks(df, displacement_threshold, ob_lookback, timeframe)
    obs = update_ob_status(obs, df)

    current_bar = len(df) - 1
    results: list[MitigationBlock] = []

    for ob in obs:
        if ob.status == OBStatus.MITIGATED:
            continue

        # Age in bars
        age = current_bar - ob.forming_bars[0] if ob.forming_bars else 0
        if age > max_lookback_bars:
            continue

        # Confidence decreases slightly with age (older = less reliable)
        age_penalty = min(0.3, age / max_lookback_bars * 0.3)
        confidence  = round(ob.confidence * (1.0 - age_penalty), 3)

        last_bar = df.iloc[-1]
        results.append(MitigationBlock(
            timestamp    = last_bar["timestamp"],  # snapshot at current bar
            confidence   = confidence,
            forming_bars = ob.forming_bars,
            timeframe    = timeframe,
            direction    = ob.direction,
            high         = ob.high,
            low          = ob.low,
            midpoint     = ob.midpoint,
            age_bars     = age,
            source_ob    = ob,
        ))

    # Sort: nearest (lowest age) first — most actionable
    results.sort(key=lambda x: x.age_bars)
    return results
