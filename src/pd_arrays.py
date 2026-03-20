"""
PD Array Detection Module.

Identifies Premium/Discount arrays on the 27-minute timeframe:
- Fair Value Gaps (FVG)
- Order Blocks (OB)
- Rejection Blocks (RB)
- Goldbach Swing Levels
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional

import pandas as pd

from .goldbach_time import is_gb_or_ce_time

class ArrayType(Enum):
    """Types of PD arrays."""

    FVG_BULLISH = "fvg_bullish"
    FVG_BEARISH = "fvg_bearish"
    ORDER_BLOCK_BULLISH = "ob_bullish"
    ORDER_BLOCK_BEARISH = "ob_bearish"
    REJECTION_BLOCK_BULLISH = "rb_bullish"
    REJECTION_BLOCK_BEARISH = "rb_bearish"
    GOLDBACH_SWING_HIGH = "goldbach_high"
    GOLDBACH_SWING_LOW = "goldbach_low"


@dataclass
class PDArray:
    """Represents a PD array zone."""

    array_type: ArrayType
    timestamp: datetime
    high: float
    low: float
    midpoint: float = field(init=False)
    is_mitigated: bool = False
    mitigation_time: Optional[datetime] = None

    def __post_init__(self):
        self.midpoint = (self.high + self.low) / 2

    def contains_price(self, price: float) -> bool:
        """Check if price is within this array zone."""
        return self.low <= price <= self.high

    def is_bullish(self) -> bool:
        """Check if this is a bullish array (demand zone)."""
        return self.array_type in [
            ArrayType.FVG_BULLISH,
            ArrayType.ORDER_BLOCK_BULLISH,
            ArrayType.REJECTION_BLOCK_BULLISH,
            ArrayType.GOLDBACH_SWING_LOW,
        ]

    def __str__(self) -> str:
        direction = "BULL" if self.is_bullish() else "BEAR"
        status = "MITIGATED" if self.is_mitigated else "ACTIVE"
        return (
            f"{self.array_type.value} [{direction}] "
            f"{self.low:.2f}-{self.high:.2f} ({status})"
        )


def detect_fvg(
    df: pd.DataFrame,
    min_gap_points: float = 5.0,
) -> List[PDArray]:
    """
    Detect Fair Value Gaps in OHLC data.

    A bullish FVG occurs when candle[i-1].high < candle[i+1].low
    A bearish FVG occurs when candle[i-1].low > candle[i+1].high

    Args:
        df: DataFrame with columns ['timestamp', 'open', 'high', 'low', 'close']
        min_gap_points: Minimum gap size to consider valid

    Returns:
        List of PDArray objects representing FVGs.
    """
    if len(df) < 3:
        return []

    fvgs = []

    for i in range(1, len(df) - 1):
        prev_candle = df.iloc[i - 1]
        curr_candle = df.iloc[i]
        next_candle = df.iloc[i + 1]

        # Bullish FVG: Gap up (prev high < next low)
        if prev_candle["high"] < next_candle["low"]:
            gap_size = next_candle["low"] - prev_candle["high"]
            if gap_size >= min_gap_points:
                fvgs.append(
                    PDArray(
                        array_type=ArrayType.FVG_BULLISH,
                        timestamp=curr_candle["timestamp"],
                        high=next_candle["low"],
                        low=prev_candle["high"],
                    )
                )

        # Bearish FVG: Gap down (prev low > next high)
        if prev_candle["low"] > next_candle["high"]:
            gap_size = prev_candle["low"] - next_candle["high"]
            if gap_size >= min_gap_points:
                fvgs.append(
                    PDArray(
                        array_type=ArrayType.FVG_BEARISH,
                        timestamp=curr_candle["timestamp"],
                        high=prev_candle["low"],
                        low=next_candle["high"],
                    )
                )

    return fvgs


def detect_order_blocks(
    df: pd.DataFrame,
    displacement_points: float = 20.0,
    lookback: int = 3,
) -> List[PDArray]:
    """
    Detect Order Blocks in OHLC data.

    A bullish OB is the last bearish candle before a bullish displacement.
    A bearish OB is the last bullish candle before a bearish displacement.

    Args:
        df: DataFrame with columns ['timestamp', 'open', 'high', 'low', 'close']
        displacement_points: Minimum move to qualify as displacement
        lookback: Candles to look back for OB after displacement

    Returns:
        List of PDArray objects representing Order Blocks.
    """
    if len(df) < lookback + 2:
        return []

    order_blocks = []

    for i in range(lookback, len(df) - 1):
        curr_candle = df.iloc[i]
        next_candle = df.iloc[i + 1]

        # Calculate displacement
        bullish_displacement = next_candle["close"] - curr_candle["close"]
        bearish_displacement = curr_candle["close"] - next_candle["close"]

        # Bullish displacement - look for last bearish candle
        if bullish_displacement >= displacement_points:
            for j in range(i, max(i - lookback, -1), -1):
                candle = df.iloc[j]
                if candle["close"] < candle["open"]:  # Bearish candle
                    order_blocks.append(
                        PDArray(
                            array_type=ArrayType.ORDER_BLOCK_BULLISH,
                            timestamp=candle["timestamp"],
                            high=candle["high"],
                            low=candle["low"],
                        )
                    )
                    break

        # Bearish displacement - look for last bullish candle
        if bearish_displacement >= displacement_points:
            for j in range(i, max(i - lookback, -1), -1):
                candle = df.iloc[j]
                if candle["close"] > candle["open"]:  # Bullish candle
                    order_blocks.append(
                        PDArray(
                            array_type=ArrayType.ORDER_BLOCK_BEARISH,
                            timestamp=candle["timestamp"],
                            high=candle["high"],
                            low=candle["low"],
                        )
                    )
                    break

    return order_blocks


def detect_rejection_blocks(
    df: pd.DataFrame,
    wick_ratio: float = 0.5,
    min_wick_points: float = 10.0,
) -> List[PDArray]:
    """
    Detect Rejection Blocks in OHLC data.

    A rejection block is a candle with a significant wick showing
    failed auction at a price level.

    Args:
        df: DataFrame with columns ['timestamp', 'open', 'high', 'low', 'close']
        wick_ratio: Minimum wick size as ratio of total range
        min_wick_points: Minimum wick size in points

    Returns:
        List of PDArray objects representing Rejection Blocks.
    """
    rejection_blocks = []

    for i in range(len(df)):
        candle = df.iloc[i]
        total_range = candle["high"] - candle["low"]

        if total_range == 0:
            continue

        body_high = max(candle["open"], candle["close"])
        body_low = min(candle["open"], candle["close"])

        upper_wick = candle["high"] - body_high
        lower_wick = body_low - candle["low"]

        # Bearish rejection (long upper wick)
        upper_wick_ratio = upper_wick / total_range
        if upper_wick_ratio >= wick_ratio and upper_wick >= min_wick_points:
            rejection_blocks.append(
                PDArray(
                    array_type=ArrayType.REJECTION_BLOCK_BEARISH,
                    timestamp=candle["timestamp"],
                    high=candle["high"],
                    low=body_high,
                )
            )

        # Bullish rejection (long lower wick)
        lower_wick_ratio = lower_wick / total_range
        if lower_wick_ratio >= wick_ratio and lower_wick >= min_wick_points:
            rejection_blocks.append(
                PDArray(
                    array_type=ArrayType.REJECTION_BLOCK_BULLISH,
                    timestamp=candle["timestamp"],
                    high=body_low,
                    low=candle["low"],
                )
            )

    return rejection_blocks


def detect_goldbach_swings(
    df: pd.DataFrame,
    lookback: int = 2,
    min_swing_points: float = 5.0,
) -> List[PDArray]:
    """
    Detect Goldbach swing highs/lows occurring at Goldbach times.

    A swing high/low is defined as a local extreme with a minimum distance
    from neighboring highs/lows, and the candle timestamp must satisfy the
    Goldbach time rule.

    Args:
        df: DataFrame with columns ['timestamp', 'open', 'high', 'low', 'close']
        lookback: Candles on each side used to confirm local extremes
        min_swing_points: Minimum separation from neighboring highs/lows

    Returns:
        List of PDArray objects representing Goldbach swing zones.
    """
    if len(df) < (lookback * 2 + 1):
        return []

    swings: List[PDArray] = []

    for i in range(lookback, len(df) - lookback):
        candle = df.iloc[i]
        ts = candle["timestamp"]

        is_valid, _, _, _, _ = is_gb_or_ce_time(ts.hour, ts.minute)
        if not is_valid:
            continue

        window = df.iloc[i - lookback : i + lookback + 1]
        prev_highs = window["high"].iloc[:lookback]
        next_highs = window["high"].iloc[lookback + 1 :]
        prev_lows = window["low"].iloc[:lookback]
        next_lows = window["low"].iloc[lookback + 1 :]

        current_high = candle["high"]
        current_low = candle["low"]

        if (
            current_high >= prev_highs.max() + min_swing_points
            and current_high >= next_highs.max() + min_swing_points
        ):
            swings.append(
                PDArray(
                    array_type=ArrayType.GOLDBACH_SWING_HIGH,
                    timestamp=ts,
                    high=current_high,
                    low=current_high - min_swing_points,
                )
            )

        if (
            current_low <= prev_lows.min() - min_swing_points
            and current_low <= next_lows.min() - min_swing_points
        ):
            swings.append(
                PDArray(
                    array_type=ArrayType.GOLDBACH_SWING_LOW,
                    timestamp=ts,
                    high=current_low + min_swing_points,
                    low=current_low,
                )
            )

    return swings


def check_mitigation(
    arrays: List[PDArray],
    df: pd.DataFrame,
) -> List[PDArray]:
    """
    Check if PD arrays have been mitigated by subsequent price action.

    An array is mitigated when price trades through it.

    Args:
        arrays: List of PDArray objects
        df: DataFrame with price data after array formation

    Returns:
        Updated list of PDArray objects with mitigation status.
    """
    for array in arrays:
        for i in range(len(df)):
            candle = df.iloc[i]

            # Skip candles before array formation
            if candle["timestamp"] <= array.timestamp:
                continue

            # Check if price traded through the array
            if array.is_bullish():
                # Bullish array mitigated if price trades below low
                if candle["low"] < array.low:
                    array.is_mitigated = True
                    array.mitigation_time = candle["timestamp"]
                    break
            else:
                # Bearish array mitigated if price trades above high
                if candle["high"] > array.high:
                    array.is_mitigated = True
                    array.mitigation_time = candle["timestamp"]
                    break

    return arrays


def get_active_arrays(
    df: pd.DataFrame,
    min_fvg_points: float = 5.0,
    displacement_points: float = 20.0,
    wick_ratio: float = 0.5,
    include_goldbach_swings: bool = True,
    goldbach_lookback: int = 2,
    goldbach_min_swing_points: float = 5.0,
) -> List[PDArray]:
    """
    Get all active (non-mitigated) PD arrays from price data.

    Args:
        df: DataFrame with OHLC data
        min_fvg_points: Minimum FVG size
        displacement_points: Minimum displacement for OBs
        wick_ratio: Minimum wick ratio for RBs

    Returns:
        List of active PDArray objects sorted by price level.
    """
    all_arrays = []

    # Detect all array types
    all_arrays.extend(detect_fvg(df, min_fvg_points))
    all_arrays.extend(detect_order_blocks(df, displacement_points))
    all_arrays.extend(detect_rejection_blocks(df, wick_ratio))
    if include_goldbach_swings:
        all_arrays.extend(
            detect_goldbach_swings(
                df,
                lookback=goldbach_lookback,
                min_swing_points=goldbach_min_swing_points,
            )
        )

    # Check mitigation
    all_arrays = check_mitigation(all_arrays, df)

    # Filter to active only
    active = [a for a in all_arrays if not a.is_mitigated]

    # Sort by midpoint price
    active.sort(key=lambda x: x.midpoint)

    return active


def find_array_at_price(
    arrays: List[PDArray],
    price: float,
    buffer_points: float = 2.0,
) -> List[PDArray]:
    """
    Find PD arrays that contain or are near a given price.

    Args:
        arrays: List of PDArray objects
        price: Current price to check
        buffer_points: Additional buffer around array zones

    Returns:
        List of arrays at or near the price.
    """
    matching = []
    for array in arrays:
        if (array.low - buffer_points) <= price <= (array.high + buffer_points):
            matching.append(array)
    return matching


if __name__ == "__main__":
    # Demo with sample data
    import numpy as np

    # Create sample 27-min data
    np.random.seed(42)
    n_candles = 50
    base_price = 18500

    timestamps = pd.date_range("2026-02-07 08:00", periods=n_candles, freq="27min")
    prices = base_price + np.cumsum(np.random.randn(n_candles) * 10)

    df = pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": prices,
            "high": prices + np.abs(np.random.randn(n_candles) * 15),
            "low": prices - np.abs(np.random.randn(n_candles) * 15),
            "close": prices + np.random.randn(n_candles) * 5,
        }
    )

    # Detect arrays
    print("Detecting PD Arrays on 27-min data...")
    print("-" * 50)

    fvgs = detect_fvg(df)
    print(f"\nFVGs found: {len(fvgs)}")
    for fvg in fvgs[:5]:
        print(f"  {fvg}")

    obs = detect_order_blocks(df)
    print(f"\nOrder Blocks found: {len(obs)}")
    for ob in obs[:5]:
        print(f"  {ob}")

    rbs = detect_rejection_blocks(df)
    print(f"\nRejection Blocks found: {len(rbs)}")
    for rb in rbs[:5]:
        print(f"  {rb}")

    # Get all active arrays
    active = get_active_arrays(df)
    print(f"\nTotal active arrays: {len(active)}")
