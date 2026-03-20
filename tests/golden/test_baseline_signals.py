"""Golden baseline tests for deterministic signal behavior."""

import pandas as pd

from src.pd_arrays import ArrayType, detect_fvg, detect_goldbach_swings, get_active_arrays
from src.signals import SignalConfig, SignalDirection, SignalScanner, SignalStrength


def load_baseline():
    return pd.read_csv(
        "tests/fixtures/ohlc_baseline.csv",
        parse_dates=["timestamp"],
    )


def test_baseline_arrays_detected():
    df = load_baseline()

    fvgs = detect_fvg(df, min_gap_points=5.0)
    assert len(fvgs) >= 1
    assert any(
        f.array_type == ArrayType.FVG_BULLISH and f.low == 103 and f.high == 110
        for f in fvgs
    )

    swings = detect_goldbach_swings(df, lookback=1, min_swing_points=5.0)
    assert len(swings) == 1
    swing = swings[0]
    assert swing.array_type == ArrayType.GOLDBACH_SWING_HIGH
    assert swing.timestamp.strftime("%H:%M") == "11:36"


def test_baseline_signal_from_goldbach_swing_override():
    df = load_baseline()
    scanner = SignalScanner(
        config=SignalConfig(
            require_pd_array=True,
            allow_goldbach_swing_override=True,
            array_buffer_points=2.0,
        )
    )

    timestamp = df.loc[df["timestamp"].dt.strftime("%H:%M") == "11:36", "timestamp"].iloc[0]
    current_price = df.loc[df["timestamp"] == timestamp, "close"].iloc[0]

    signal = scanner.scan(
        current_price=current_price,
        htf_data=df,
        timestamp=timestamp,
    )

    assert signal is not None
    assert signal.direction == SignalDirection.SHORT
    assert signal.strength in {SignalStrength.MODERATE, SignalStrength.PREMIUM}


def test_baseline_no_signal_outside_goldbach_time():
    df = load_baseline()
    scanner = SignalScanner(
        config=SignalConfig(require_pd_array=True, allow_goldbach_swing_override=True)
    )

    timestamp = df.loc[df["timestamp"].dt.strftime("%H:%M") == "10:15", "timestamp"].iloc[0]
    current_price = df.loc[df["timestamp"] == timestamp, "close"].iloc[0]

    signal = scanner.scan(
        current_price=current_price,
        htf_data=df,
        timestamp=timestamp,
    )

    assert signal is None
