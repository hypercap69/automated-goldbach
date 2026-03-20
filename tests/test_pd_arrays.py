"""Tests for PD array detection module."""

from datetime import datetime

import pandas as pd
import pytest

from src.pd_arrays import (
    ArrayType,
    PDArray,
    detect_fvg,
    detect_goldbach_swings,
    detect_order_blocks,
    detect_rejection_blocks,
    find_array_at_price,
)


@pytest.fixture
def sample_ohlc_data():
    """Create sample OHLC data for testing."""
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2026-02-07", periods=10, freq="27min"),
            "open": [100, 102, 105, 103, 108, 107, 110, 108, 112, 110],
            "high": [103, 106, 108, 107, 112, 111, 115, 113, 118, 115],
            "low": [99, 101, 103, 101, 105, 104, 107, 105, 109, 108],
            "close": [102, 105, 103, 106, 107, 110, 108, 111, 110, 113],
        }
    )


@pytest.fixture
def fvg_data():
    """Create data with a clear FVG."""
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2026-02-07", periods=5, freq="27min"),
            "open": [100, 102, 115, 118, 120],  # Big gap between candle 1 and 3
            "high": [103, 105, 120, 122, 125],
            "low": [98, 100, 112, 115, 118],  # Candle 3 low (112) > Candle 1 high (105)
            "close": [102, 104, 118, 120, 123],
        }
    )


class TestPDArray:
    """Tests for PDArray dataclass."""

    def test_midpoint_calculation(self):
        """Test midpoint is calculated correctly."""
        array = PDArray(
            array_type=ArrayType.FVG_BULLISH,
            timestamp=datetime.now(),
            high=100.0,
            low=90.0,
        )
        assert array.midpoint == 95.0

    def test_contains_price(self):
        """Test price containment check."""
        array = PDArray(
            array_type=ArrayType.FVG_BULLISH,
            timestamp=datetime.now(),
            high=100.0,
            low=90.0,
        )
        assert array.contains_price(95.0) is True
        assert array.contains_price(90.0) is True  # Edge
        assert array.contains_price(100.0) is True  # Edge
        assert array.contains_price(89.0) is False
        assert array.contains_price(101.0) is False

    def test_is_bullish(self):
        """Test bullish array identification."""
        bullish_types = [
            ArrayType.FVG_BULLISH,
            ArrayType.ORDER_BLOCK_BULLISH,
            ArrayType.REJECTION_BLOCK_BULLISH,
            ArrayType.GOLDBACH_SWING_LOW,
        ]
        bearish_types = [
            ArrayType.FVG_BEARISH,
            ArrayType.ORDER_BLOCK_BEARISH,
            ArrayType.REJECTION_BLOCK_BEARISH,
            ArrayType.GOLDBACH_SWING_HIGH,
        ]

        for arr_type in bullish_types:
            array = PDArray(
                array_type=arr_type,
                timestamp=datetime.now(),
                high=100.0,
                low=90.0,
            )
            assert array.is_bullish() is True

        for arr_type in bearish_types:
            array = PDArray(
                array_type=arr_type,
                timestamp=datetime.now(),
                high=100.0,
                low=90.0,
            )
            assert array.is_bullish() is False


class TestDetectFVG:
    """Tests for FVG detection."""

    def test_detect_bullish_fvg(self, fvg_data):
        """Test detection of bullish FVG."""
        fvgs = detect_fvg(fvg_data, min_gap_points=5.0)

        # Should detect the gap between candle 1 high (105) and candle 3 low (112)
        bullish_fvgs = [f for f in fvgs if f.array_type == ArrayType.FVG_BULLISH]
        assert len(bullish_fvgs) >= 1

    def test_no_fvg_when_gap_too_small(self, sample_ohlc_data):
        """Test that small gaps are filtered out."""
        fvgs = detect_fvg(sample_ohlc_data, min_gap_points=50.0)
        assert len(fvgs) == 0

    def test_minimum_candles_required(self):
        """Test that at least 3 candles are needed."""
        small_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2026-02-07", periods=2, freq="27min"),
                "open": [100, 102],
                "high": [103, 106],
                "low": [99, 101],
                "close": [102, 105],
            }
        )
        fvgs = detect_fvg(small_df)
        assert len(fvgs) == 0


class TestDetectOrderBlocks:
    """Tests for Order Block detection."""

    def test_detect_order_blocks(self, sample_ohlc_data):
        """Test basic order block detection."""
        obs = detect_order_blocks(sample_ohlc_data, displacement_points=3.0)
        # Should find some OBs with relaxed parameters
        assert isinstance(obs, list)

    def test_no_ob_without_displacement(self, sample_ohlc_data):
        """Test that OBs require displacement."""
        obs = detect_order_blocks(sample_ohlc_data, displacement_points=100.0)
        assert len(obs) == 0


class TestDetectRejectionBlocks:
    """Tests for Rejection Block detection."""

    def test_detect_rejection_blocks(self):
        """Test detection of rejection blocks."""
        # Create data with obvious wick
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2026-02-07", periods=3, freq="27min"),
                "open": [100, 100, 100],
                "high": [100, 150, 100],  # Big upper wick on candle 2
                "low": [90, 99, 90],
                "close": [95, 101, 95],  # Close near open (small body)
            }
        )
        rbs = detect_rejection_blocks(df, wick_ratio=0.5, min_wick_points=10.0)
        bearish_rbs = [r for r in rbs if r.array_type == ArrayType.REJECTION_BLOCK_BEARISH]
        assert len(bearish_rbs) >= 1


class TestDetectGoldbachSwings:
    """Tests for Goldbach swing detection."""

    def test_detect_goldbach_swing_high(self):
        """Detect swing high at a Goldbach time."""
        df = pd.DataFrame(
            {
                "timestamp": pd.to_datetime(
                    [
                        "2026-02-07 11:09:00",
                        "2026-02-07 11:36:00",  # Goldbach time (:36)
                        "2026-02-07 12:03:00",
                    ]
                ),
                "open": [110, 120, 112],
                "high": [112, 130, 118],
                "low": [108, 118, 110],
                "close": [111, 125, 114],
            }
        )
        swings = detect_goldbach_swings(df, lookback=1, min_swing_points=5.0)
        assert len(swings) == 1
        assert swings[0].array_type == ArrayType.GOLDBACH_SWING_HIGH

class TestFindArrayAtPrice:
    """Tests for find_array_at_price function."""

    def test_find_arrays_at_price(self):
        """Test finding arrays at a specific price."""
        arrays = [
            PDArray(
                array_type=ArrayType.FVG_BULLISH,
                timestamp=datetime.now(),
                high=100.0,
                low=90.0,
            ),
            PDArray(
                array_type=ArrayType.ORDER_BLOCK_BEARISH,
                timestamp=datetime.now(),
                high=120.0,
                low=110.0,
            ),
        ]

        # Price in first array
        found = find_array_at_price(arrays, 95.0)
        assert len(found) == 1
        assert found[0].array_type == ArrayType.FVG_BULLISH

        # Price in second array
        found = find_array_at_price(arrays, 115.0)
        assert len(found) == 1
        assert found[0].array_type == ArrayType.ORDER_BLOCK_BEARISH

        # Price not in any array
        found = find_array_at_price(arrays, 105.0)
        assert len(found) == 0

    def test_buffer_extends_zone(self):
        """Test that buffer extends the search zone."""
        arrays = [
            PDArray(
                array_type=ArrayType.FVG_BULLISH,
                timestamp=datetime.now(),
                high=100.0,
                low=90.0,
            ),
        ]

        # Price just outside without buffer
        found = find_array_at_price(arrays, 88.0, buffer_points=0.0)
        assert len(found) == 0

        # Price just outside with buffer
        found = find_array_at_price(arrays, 88.0, buffer_points=3.0)
        assert len(found) == 1
