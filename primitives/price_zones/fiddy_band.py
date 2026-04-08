"""
Fiddy Band (Proprietary) — 40-60% retracement zone of a PD array.

More forgiving than exact CE (50%) but more precise than full OTE (62-79%).
Acts as a tolerance band around the CE for entry trigger purposes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union

from primitives.base import Detection, Direction
from primitives.pd_arrays.fvg import FVG
from primitives.pd_arrays.order_block import OrderBlock
from primitives.pd_arrays.breaker import BreakerBlock
from primitives.pd_arrays.rejection import RejectionBlock
from primitives.pd_arrays.void import LiquidityVoid

PDArray = Union[FVG, OrderBlock, BreakerBlock, RejectionBlock, LiquidityVoid]


@dataclass
class FiddyBand(Detection):
    """40-60% retracement band around the CE of a PD array."""
    high:         float    # 60% level (upper band)
    low:          float    # 40% level (lower band)
    ce:           float    # 50% midpoint (exact CE)
    parent_array: PDArray
    direction:    Direction


def get_fiddy_band(
    array: PDArray,
    band_low_pct: float = 0.40,
    band_high_pct: float = 0.60,
    timeframe: str = "unknown",
) -> FiddyBand:
    """
    Compute the Fiddy Band for a PD array.

    Args:
        array:         A PD array with high and low attributes.
        band_low_pct:  Lower bound of the band (default 40%).
        band_high_pct: Upper bound of the band (default 60%).
        timeframe:     Label for the output.

    Returns:
        FiddyBand detection.
    """
    rng  = array.high - array.low
    lo   = array.low + rng * band_low_pct
    hi   = array.low + rng * band_high_pct
    mid  = (lo + hi) / 2

    return FiddyBand(
        timestamp    = array.timestamp,
        confidence   = array.confidence,
        forming_bars = array.forming_bars,
        timeframe    = timeframe,
        high         = round(hi, 4),
        low          = round(lo, 4),
        ce           = round(mid, 4),
        parent_array = array,
        direction    = array.direction,
    )


def get_fiddy_bands(
    arrays: list[PDArray],
    band_low_pct: float = 0.40,
    band_high_pct: float = 0.60,
    timeframe: str = "unknown",
) -> list[FiddyBand]:
    """Compute Fiddy Bands for a list of PD arrays."""
    return [get_fiddy_band(a, band_low_pct, band_high_pct, timeframe) for a in arrays]
