"""
Shared test fixtures for SMC primitives tests.
"""

import pandas as pd
import numpy as np
import pytest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")


def make_ohlcv(
    n: int = 100,
    base: float = 20000.0,
    seed: int = 42,
    freq: str = "5min",
    start: str = "2026-01-02 09:30",
    tz: str = "America/New_York",
) -> pd.DataFrame:
    """Create a synthetic OHLCV DataFrame for testing."""
    rng = np.random.default_rng(seed)
    ts  = pd.date_range(start, periods=n, freq=freq, tz=tz)

    closes = base + np.cumsum(rng.normal(0, 10, n))
    highs  = closes + np.abs(rng.normal(0, 8, n))
    lows   = closes - np.abs(rng.normal(0, 8, n))
    opens  = closes + rng.normal(0, 5, n)
    vols   = rng.integers(1000, 10000, n).astype(float)

    return pd.DataFrame({
        "timestamp": ts,
        "open":      opens,
        "high":      highs,
        "low":       lows,
        "close":     closes,
        "volume":    vols,
    })


def make_trending_up(n: int = 60, base: float = 20000.0) -> pd.DataFrame:
    """Create a consistently uptrending OHLCV DataFrame."""
    rng = np.random.default_rng(1)
    ts  = pd.date_range("2026-01-02 09:30", periods=n, freq="5min", tz="America/New_York")
    # Step of 2 vs noise std of 5–8 ensures price zigzags up, creating detectable swings
    closes = base + np.arange(n) * 2 + rng.normal(0, 5, n)
    highs  = closes + np.abs(rng.normal(6, 3, n))
    lows   = closes - np.abs(rng.normal(6, 3, n))
    opens  = closes - rng.normal(2, 1, n)
    return pd.DataFrame({
        "timestamp": ts, "open": opens, "high": highs,
        "low": lows, "close": closes, "volume": np.ones(n) * 5000,
    })


def make_trending_down(n: int = 60, base: float = 20300.0) -> pd.DataFrame:
    """Create a consistently downtrending OHLCV DataFrame."""
    rng = np.random.default_rng(2)
    ts  = pd.date_range("2026-01-02 09:30", periods=n, freq="5min", tz="America/New_York")
    closes = base - np.arange(n) * 2 + rng.normal(0, 5, n)
    highs  = closes + np.abs(rng.normal(6, 3, n))
    lows   = closes - np.abs(rng.normal(6, 3, n))
    opens  = closes + rng.normal(2, 1, n)
    return pd.DataFrame({
        "timestamp": ts, "open": opens, "high": highs,
        "low": lows, "close": closes, "volume": np.ones(n) * 5000,
    })


@pytest.fixture
def random_df():
    return make_ohlcv()

@pytest.fixture
def trending_up_df():
    return make_trending_up()

@pytest.fixture
def trending_down_df():
    return make_trending_down()
