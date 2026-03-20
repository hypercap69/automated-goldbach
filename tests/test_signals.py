"""Tests for signal generation logic."""

from datetime import datetime

from src.goldbach_time import GoldbachTime
from src.pd_arrays import ArrayType, PDArray
from src.signals import SignalConfig, SignalDirection, SignalStrength, generate_signal


def test_generate_signal_requires_pd_array():
    """When PD arrays are required, empty arrays should yield no signal."""
    goldbach_time = GoldbachTime(hour=10, minute=35, rule="exact", value=35)
    signal = generate_signal(
        current_price=100.0,
        goldbach_time=goldbach_time,
        active_arrays=[],
        config=SignalConfig(require_pd_array=True),
        arrays_at_price=[],
    )
    assert signal is None


def test_generate_signal_direction_and_strength():
    """Verify direction and strength from bullish array confluence."""
    goldbach_time = GoldbachTime(hour=10, minute=35, rule="exact", value=35)
    arrays = [
        PDArray(
            array_type=ArrayType.FVG_BULLISH,
            timestamp=datetime.now(),
            high=101.0,
            low=99.0,
        )
    ]

    signal = generate_signal(
        current_price=100.0,
        goldbach_time=goldbach_time,
        active_arrays=arrays,
        config=SignalConfig(require_pd_array=True),
        arrays_at_price=arrays,
    )

    assert signal is not None
    assert signal.direction == SignalDirection.LONG
    assert signal.strength == SignalStrength.MODERATE
