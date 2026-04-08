"""
Premium / Discount Zone detection.

Above equilibrium (50%) of HTF range = Premium (sell).
Below equilibrium (50%) of HTF range = Discount (buy).

Simple to implement, powerful filter — core ICT concept.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.structure.swing import detect_swings


class Zone(Enum):
    PREMIUM     = "premium"
    DISCOUNT    = "discount"
    EQUILIBRIUM = "equilibrium"   # within ±5% of 50%


@dataclass
class PremiumDiscount(Detection):
    """Price zone classification relative to the HTF range equilibrium."""
    equilibrium: float         # 50% of the swing range
    range_high:  float
    range_low:   float
    zone:        Zone
    pct_from_eq: float         # positive = above eq, negative = below
    current_price: float


def detect_premium_discount(
    df: pd.DataFrame,
    htf_df: Optional[pd.DataFrame] = None,
    confirmation_bars: int = 3,
    equilibrium_band: float = 0.05,   # ±5% around 50% = equilibrium zone
    timeframe: str = "unknown",
) -> PremiumDiscount:
    """
    Classify the current price as Premium, Discount, or Equilibrium.

    Args:
        df:                 LTF OHLC DataFrame (provides current price).
        htf_df:             HTF OHLC DataFrame for swing detection.
                            If None, uses df itself (single-timeframe mode).
        confirmation_bars:  Bars to confirm HTF swing points.
        equilibrium_band:   ±fraction around 50% that counts as equilibrium.
        timeframe:          Label for output.

    Returns:
        A single PremiumDiscount detection at the current bar.
    """
    validate_ohlc(df)
    source_df = htf_df if htf_df is not None else df

    swings = detect_swings(source_df, confirmation_bars, timeframe)
    highs  = [s for s in swings if s.is_high]
    lows   = [s for s in swings if s.is_low]

    # Use most recent swing high + swing low to define the range
    if highs and lows:
        range_high = max(s.price for s in highs[-3:])
        range_low  = min(s.price for s in lows[-3:])
    else:
        range_high = source_df["high"].max()
        range_low  = source_df["low"].min()

    current_price = df.iloc[-1]["close"]
    last_ts       = df.iloc[-1]["timestamp"]
    rng           = range_high - range_low

    if rng == 0:
        zone = Zone.EQUILIBRIUM
        pct  = 0.0
        eq   = current_price
    else:
        eq   = range_low + rng * 0.5
        pct  = (current_price - eq) / rng   # positive = above eq

        if abs(pct) <= equilibrium_band:
            zone = Zone.EQUILIBRIUM
        elif pct > 0:
            zone = Zone.PREMIUM
        else:
            zone = Zone.DISCOUNT

    conf = 0.8 if zone != Zone.EQUILIBRIUM else 0.5

    return PremiumDiscount(
        timestamp     = last_ts,
        confidence    = conf,
        forming_bars  = [],
        timeframe     = timeframe,
        equilibrium   = round(eq, 4),
        range_high    = round(range_high, 4),
        range_low     = round(range_low,  4),
        zone          = zone,
        pct_from_eq   = round(pct, 4),
        current_price = current_price,
    )
