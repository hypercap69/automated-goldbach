"""
Internal vs External Structure alignment (multi-timeframe).

External structure = HTF swing points (the "big picture" trend).
Internal structure = LTF swing points within an HTF leg (sub-structure).

Alignment = both timeframes trending the same way.
Divergent  = LTF is showing counter-trend structure inside HTF leg.
             → potential trap for counter-trend traders.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.structure.swing import SwingPoint, detect_swings
from primitives.structure.choch import _classify_trend


class Alignment(Enum):
    ALIGNED   = "aligned"    # HTF and LTF trending same direction
    DIVERGENT = "divergent"  # LTF counter-trend inside HTF leg


@dataclass
class StructureContext(Detection):
    """Multi-timeframe structure alignment snapshot."""
    external_trend:  Optional[Direction]   # HTF trend (None if unclear)
    internal_trend:  Optional[Direction]   # LTF trend (None if unclear)
    alignment:       Alignment
    htf_timeframe:   str
    ltf_timeframe:   str
    htf_swings:      list[SwingPoint]
    ltf_swings:      list[SwingPoint]


def detect_structure_context(
    htf_df: pd.DataFrame,
    ltf_df: pd.DataFrame,
    confirmation_bars_htf: int = 3,
    confirmation_bars_ltf: int = 3,
    min_trend_swings: int = 4,
    htf_timeframe: str = "htf",
    ltf_timeframe: str = "ltf",
) -> StructureContext:
    """
    Compute multi-timeframe structure context at the most recent bar.

    Detects swing points on both timeframes, determines trend direction on
    each, and returns an alignment assessment.

    Args:
        htf_df:               Higher-timeframe OHLC DataFrame.
        ltf_df:               Lower-timeframe OHLC DataFrame.
        confirmation_bars_htf: Swing confirmation bars for HTF.
        confirmation_bars_ltf: Swing confirmation bars for LTF.
        min_trend_swings:     Minimum swings to classify a trend.
        htf_timeframe:        Label for HTF (e.g. "1h").
        ltf_timeframe:        Label for LTF (e.g. "5m").

    Returns:
        StructureContext at the latest bar of the LTF DataFrame.
    """
    validate_ohlc(htf_df)
    validate_ohlc(ltf_df)

    htf_swings = detect_swings(htf_df, confirmation_bars_htf, htf_timeframe)
    ltf_swings = detect_swings(ltf_df, confirmation_bars_ltf, ltf_timeframe)

    external_trend = _classify_trend(htf_swings, min_trend_swings)
    internal_trend = _classify_trend(ltf_swings, min_trend_swings)

    if external_trend is None or internal_trend is None:
        alignment = Alignment.DIVERGENT  # treat unknown as divergent (conservative)
    elif external_trend == internal_trend:
        alignment = Alignment.ALIGNED
    else:
        alignment = Alignment.DIVERGENT

    # Confidence: higher when both trends are clearly defined
    conf = 0.9 if (external_trend and internal_trend) else 0.4

    last_bar = ltf_df.iloc[-1]
    return StructureContext(
        timestamp      = last_bar["timestamp"],
        confidence     = conf,
        forming_bars   = [],
        timeframe      = ltf_timeframe,
        external_trend = external_trend,
        internal_trend = internal_trend,
        alignment      = alignment,
        htf_timeframe  = htf_timeframe,
        ltf_timeframe  = ltf_timeframe,
        htf_swings     = htf_swings,
        ltf_swings     = ltf_swings,
    )
