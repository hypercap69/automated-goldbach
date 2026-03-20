"""
Signal Generation Module.

Combines Goldbach time filter with PD array detection
to generate trading signals.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import List, Optional

import pandas as pd

from .goldbach_time import GoldbachTime, get_current_goldbach_status
from .pd_arrays import ArrayType, PDArray, find_array_at_price, get_active_arrays


class SignalDirection(Enum):
    """Trading signal direction."""

    LONG = "long"
    SHORT = "short"


class SignalStrength(Enum):
    """Signal strength based on confluences."""

    WEAK = 1  # Goldbach time only
    MODERATE = 2  # Goldbach time + 1 PD array
    STRONG = 3  # Goldbach time + 2+ PD arrays
    PREMIUM = 4  # Goldbach time + PD array + previous Goldbach swing


@dataclass
class TradingSignal:
    """Represents a trading signal."""

    timestamp: datetime
    direction: SignalDirection
    strength: SignalStrength
    entry_price: float
    stop_price: float
    target_price: float
    goldbach_time: GoldbachTime
    pd_arrays: List[PDArray]
    notes: str = ""

    @property
    def risk_points(self) -> float:
        """Calculate risk in points."""
        return abs(self.entry_price - self.stop_price)

    @property
    def reward_points(self) -> float:
        """Calculate reward in points."""
        return abs(self.target_price - self.entry_price)

    @property
    def risk_reward_ratio(self) -> float:
        """Calculate R:R ratio."""
        if self.risk_points == 0:
            return 0
        return self.reward_points / self.risk_points

    def __str__(self) -> str:
        return (
            f"SIGNAL: {self.direction.value.upper()} @ {self.entry_price:.2f}\n"
            f"  Time: {self.goldbach_time}\n"
            f"  Strength: {self.strength.name}\n"
            f"  Stop: {self.stop_price:.2f} | Target: {self.target_price:.2f}\n"
            f"  R:R = 1:{self.risk_reward_ratio:.1f}\n"
            f"  Arrays: {len(self.pd_arrays)}"
        )


@dataclass
class SignalConfig:
    """Configuration for signal generation."""

    stop_points: float = 25.0
    target_points: float = 50.0
    min_rr_ratio: float = 1.5
    array_buffer_points: float = 3.0
    require_pd_array: bool = True
    allow_goldbach_swing_override: bool = True


def generate_signal(
    current_price: float,
    goldbach_time: GoldbachTime,
    active_arrays: List[PDArray],
    config: SignalConfig = SignalConfig(),
    arrays_at_price: Optional[List[PDArray]] = None,
) -> Optional[TradingSignal]:
    """
    Generate a trading signal based on current conditions.

    Args:
        current_price: Current market price
        goldbach_time: The Goldbach time context
        active_arrays: List of active PD arrays
        config: Signal configuration

    Returns:
        TradingSignal if conditions met, None otherwise.
    """
    # Find arrays at current price unless provided
    if arrays_at_price is None:
        arrays_at_price = find_array_at_price(
            active_arrays,
            current_price,
            config.array_buffer_points,
        )

    if config.require_pd_array and not arrays_at_price:
        return None

    # Determine direction based on array types
    bullish_count = sum(1 for a in arrays_at_price if a.is_bullish())
    bearish_count = len(arrays_at_price) - bullish_count

    if bullish_count > bearish_count:
        direction = SignalDirection.LONG
        stop_price = current_price - config.stop_points
        target_price = current_price + config.target_points
    elif bearish_count > bullish_count:
        direction = SignalDirection.SHORT
        stop_price = current_price + config.stop_points
        target_price = current_price - config.target_points
    else:
        # Equal or no arrays - use array with best structure
        if arrays_at_price:
            # Prioritize FVGs over other arrays
            fvgs = [a for a in arrays_at_price if "fvg" in a.array_type.value]
            if fvgs:
                if fvgs[0].is_bullish():
                    direction = SignalDirection.LONG
                else:
                    direction = SignalDirection.SHORT
            else:
                # Default to first array's bias
                if arrays_at_price[0].is_bullish():
                    direction = SignalDirection.LONG
                else:
                    direction = SignalDirection.SHORT
        else:
            return None

        if direction == SignalDirection.LONG:
            stop_price = current_price - config.stop_points
            target_price = current_price + config.target_points
        else:
            stop_price = current_price + config.stop_points
            target_price = current_price - config.target_points

    # Calculate strength
    num_arrays = len(arrays_at_price)
    has_goldbach_swing = any(
        "goldbach" in a.array_type.value for a in arrays_at_price
    )

    if has_goldbach_swing and num_arrays >= 2:
        strength = SignalStrength.PREMIUM
    elif num_arrays >= 2:
        strength = SignalStrength.STRONG
    elif num_arrays == 1:
        strength = SignalStrength.MODERATE
    else:
        strength = SignalStrength.WEAK

    # Build notes
    array_types = [a.array_type.value for a in arrays_at_price]
    notes = f"Arrays: {', '.join(array_types)}" if array_types else "Time only"

    return TradingSignal(
        timestamp=datetime.now(),
        direction=direction,
        strength=strength,
        entry_price=current_price,
        stop_price=stop_price,
        target_price=target_price,
        goldbach_time=goldbach_time,
        pd_arrays=arrays_at_price,
        notes=notes,
    )


class SignalScanner:
    """
    Scans for trading signals in real-time or on historical data.
    """

    def __init__(self, config: SignalConfig = SignalConfig()):
        self.config = config
        self.signals: List[TradingSignal] = []

    def scan(
        self,
        current_price: float,
        htf_data: pd.DataFrame,
        timestamp: Optional[datetime] = None,
    ) -> Optional[TradingSignal]:
        """
        Scan for a signal at the current moment.

        Args:
            current_price: Current market price
            htf_data: 27-minute OHLC data for PD array detection
            timestamp: Optional timestamp (default: now)

        Returns:
            TradingSignal if valid setup, None otherwise.
        """
        # Check if it's a Goldbach time
        is_goldbach, goldbach_time = get_current_goldbach_status(timestamp)

        if not is_goldbach:
            return None

        # Get active PD arrays
        active_arrays = get_active_arrays(htf_data)

        arrays_at_price = find_array_at_price(
            active_arrays,
            current_price,
            self.config.array_buffer_points,
        )

        if self.config.require_pd_array and not arrays_at_price:
            if self.config.allow_goldbach_swing_override and timestamp is not None:
                swing_at_time = [
                    a
                    for a in active_arrays
                    if a.array_type in {
                        ArrayType.GOLDBACH_SWING_HIGH,
                        ArrayType.GOLDBACH_SWING_LOW,
                    }
                    and a.timestamp == timestamp
                ]
                if swing_at_time:
                    arrays_at_price = swing_at_time
            if self.config.require_pd_array and not arrays_at_price:
                return None

        # Generate signal
        signal = generate_signal(
            current_price=current_price,
            goldbach_time=goldbach_time,
            active_arrays=active_arrays,
            config=self.config,
            arrays_at_price=arrays_at_price,
        )

        if signal:
            self.signals.append(signal)

        return signal

    def get_signal_stats(self) -> dict:
        """Get statistics on generated signals."""
        if not self.signals:
            return {"total": 0}

        longs = sum(1 for s in self.signals if s.direction == SignalDirection.LONG)
        shorts = len(self.signals) - longs

        strength_counts = {}
        for s in self.signals:
            strength_counts[s.strength.name] = (
                strength_counts.get(s.strength.name, 0) + 1
            )

        avg_rr = sum(s.risk_reward_ratio for s in self.signals) / len(self.signals)

        return {
            "total": len(self.signals),
            "longs": longs,
            "shorts": shorts,
            "strength_breakdown": strength_counts,
            "avg_rr_ratio": round(avg_rr, 2),
        }


if __name__ == "__main__":
    # Demo signal generation
    import numpy as np

    from .goldbach_time import GoldbachTime

    print("Signal Generator Demo")
    print("=" * 50)

    # Create a mock Goldbach time
    mock_gt = GoldbachTime(hour=21, minute=14, rule="sum", value=35)

    # Create mock arrays
    mock_arrays = [
        PDArray(
            array_type=ArrayType.FVG_BULLISH,
            timestamp=datetime.now(),
            high=18455.0,
            low=18445.0,
        ),
        PDArray(
            array_type=ArrayType.ORDER_BLOCK_BULLISH,
            timestamp=datetime.now(),
            high=18460.0,
            low=18440.0,
        ),
    ]

    # Generate signal
    config = SignalConfig(stop_points=25, target_points=50)
    signal = generate_signal(
        current_price=18450.0,
        goldbach_time=mock_gt,
        active_arrays=mock_arrays,
        config=config,
    )

    if signal:
        print(signal)
    else:
        print("No signal generated")
