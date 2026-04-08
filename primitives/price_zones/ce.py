"""
Consequent Encroachment (CE) computation.

The 50% midpoint of any PD array. ICT teaches price often reacts at the
exact midpoint of a zone. CE is already stored as `midpoint` on every PD
array; this module provides helpers to extract and use it.

CE is not a standalone detection — it's a derived level from any PD array.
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
class CE(Detection):
    """Consequent Encroachment — the midpoint of a PD array."""
    price_level:  float
    parent_array: PDArray
    direction:    Direction


def get_ce(array: PDArray, timeframe: str = "unknown") -> CE:
    """
    Extract the CE (midpoint) from any PD array.

    Args:
        array:     A PD array with high, low, and midpoint attributes.
        timeframe: Label for the output.

    Returns:
        CE detection at the array's midpoint.
    """
    mid = getattr(array, "midpoint", (array.high + array.low) / 2)
    return CE(
        timestamp    = array.timestamp,
        confidence   = array.confidence,
        forming_bars = array.forming_bars,
        timeframe    = timeframe,
        price_level  = round(mid, 4),
        parent_array = array,
        direction    = array.direction,
    )


def get_ces(arrays: list[PDArray], timeframe: str = "unknown") -> list[CE]:
    """Extract CE levels from a list of PD arrays."""
    return [get_ce(a, timeframe) for a in arrays]
