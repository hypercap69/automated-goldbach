"""Tests for the PD Arrays domain."""

import pandas as pd
import numpy as np
import pytest

from primitives.base import Direction
from primitives.pd_arrays.fvg import detect_fvg, update_fvg_status, FVGStatus
from primitives.pd_arrays.order_block import detect_order_blocks, update_ob_status, OBStatus
from primitives.pd_arrays.breaker import detect_breakers
from primitives.pd_arrays.mitigation import detect_mitigation_blocks
from primitives.pd_arrays.rejection import detect_rejection_blocks
from primitives.pd_arrays.propulsion import detect_propulsion_blocks
from primitives.pd_arrays.void import detect_liquidity_voids

from .conftest import make_ohlcv


def make_fvg_df(direction="bull"):
    """Create a DataFrame with a guaranteed FVG."""
    ts = pd.date_range("2026-01-02 09:30", periods=5, freq="5min", tz="America/New_York")
    if direction == "bull":
        # candle 0 high = 100, candle 2 low = 105  → bullish FVG [100, 105]
        data = {
            "timestamp": ts,
            "open":  [100, 101, 106, 107, 108],
            "high":  [100, 103, 110, 111, 112],
            "low":   [ 98,  99, 105, 106, 107],
            "close": [ 99, 102, 108, 109, 110],
            "volume": [1000]*5,
        }
    else:
        # candle 0 low = 110, candle 2 high = 105 → bearish FVG [105, 110]
        data = {
            "timestamp": ts,
            "open":  [110, 109, 104, 103, 102],
            "high":  [112, 111, 105, 104, 103],
            "low":   [110, 108, 100,  99,  98],
            "close": [111, 109, 101, 100,  99],
            "volume": [1000]*5,
        }
    return pd.DataFrame(data)


# ── FVG ───────────────────────────────────────────────────────────────────────

class TestFVG:
    def test_detects_bullish_fvg(self):
        df   = make_fvg_df("bull")
        fvgs = detect_fvg(df, min_gap_points=1.0)
        bulls = [f for f in fvgs if f.direction == Direction.BULL]
        assert len(bulls) >= 1

    def test_detects_bearish_fvg(self):
        df   = make_fvg_df("bear")
        fvgs = detect_fvg(df, min_gap_points=1.0)
        bears = [f for f in fvgs if f.direction == Direction.BEAR]
        assert len(bears) >= 1

    def test_midpoint_is_average(self):
        for fvg in detect_fvg(make_fvg_df("bull"), min_gap_points=1.0):
            assert abs(fvg.midpoint - (fvg.high + fvg.low) / 2) < 1e-6

    def test_confidence_in_range(self, random_df):
        for fvg in detect_fvg(random_df):
            assert 0.0 <= fvg.confidence <= 1.0

    def test_size_positive(self):
        for fvg in detect_fvg(make_fvg_df("bull"), min_gap_points=1.0):
            assert fvg.size > 0

    def test_min_gap_filters_small_fvgs(self):
        df    = make_fvg_df("bull")
        large = detect_fvg(df, min_gap_points=100.0)
        assert len(large) == 0

    def test_mitigation_marks_status(self):
        df = make_fvg_df("bull")
        fvgs = detect_fvg(df, min_gap_points=1.0)
        # Add a candle that goes below fvg.low
        extra_ts = pd.date_range("2026-01-02 10:00", periods=1, freq="5min", tz="America/New_York")
        extra = pd.DataFrame({
            "timestamp": extra_ts, "open": [110], "high": [111],
            "low": [95], "close": [95], "volume": [1000],
        })
        full = pd.concat([df, extra], ignore_index=True)
        updated = update_fvg_status(fvgs, full)
        mitigated = [f for f in updated if f.status == FVGStatus.MITIGATED]
        assert len(mitigated) >= 1


# ── Order Block ───────────────────────────────────────────────────────────────

class TestOrderBlock:
    def test_returns_list(self, random_df):
        assert isinstance(detect_order_blocks(random_df), list)

    def test_bull_ob_is_bearish_candle(self, random_df):
        for ob in detect_order_blocks(random_df):
            if ob.direction == Direction.BULL:
                bar = random_df.iloc[ob.forming_bars[0]]
                assert bar["close"] <= bar["open"]   # bearish candle

    def test_bear_ob_is_bullish_candle(self, random_df):
        for ob in detect_order_blocks(random_df):
            if ob.direction == Direction.BEAR:
                bar = random_df.iloc[ob.forming_bars[0]]
                assert bar["close"] >= bar["open"]   # bullish candle

    def test_midpoint_correct(self, random_df):
        for ob in detect_order_blocks(random_df):
            assert abs(ob.midpoint - (ob.high + ob.low) / 2) < 1e-6

    def test_mitigation_updates_status(self, random_df):
        obs = detect_order_blocks(random_df)
        updated = update_ob_status(obs, random_df)
        statuses = {o.status for o in updated}
        assert statuses.issubset({OBStatus.UNMITIGATED, OBStatus.MITIGATED})


# ── Breaker Block ─────────────────────────────────────────────────────────────

class TestBreaker:
    def test_returns_list(self, random_df):
        assert isinstance(detect_breakers(random_df), list)

    def test_breaker_flips_polarity(self, random_df):
        breakers = detect_breakers(random_df)
        for bb in breakers:
            assert bb.direction != bb.original_ob.direction

    def test_confidence_reduced_from_ob(self, random_df):
        breakers = detect_breakers(random_df)
        for bb in breakers:
            assert bb.confidence <= bb.original_ob.confidence + 0.01  # rounding tolerance


# ── Mitigation Block ──────────────────────────────────────────────────────────

class TestMitigation:
    def test_returns_list(self, random_df):
        result = detect_mitigation_blocks(random_df)
        assert isinstance(result, list)

    def test_all_unmitigated(self, random_df):
        """Mitigation blocks should all be unmitigated OBs."""
        from primitives.pd_arrays.order_block import OBStatus
        result = detect_mitigation_blocks(random_df)
        # All returned blocks should reference unmitigated OBs
        for mb in result:
            assert mb.source_ob.status == OBStatus.UNMITIGATED

    def test_age_nonnegative(self, random_df):
        for mb in detect_mitigation_blocks(random_df):
            assert mb.age_bars >= 0


# ── Rejection Block ───────────────────────────────────────────────────────────

class TestRejection:
    def test_wick_pct_above_threshold(self, random_df):
        for rb in detect_rejection_blocks(random_df, min_wick_pct=0.5):
            assert rb.wick_pct >= 0.5

    def test_bull_rb_has_lower_wick(self, random_df):
        for rb in detect_rejection_blocks(random_df):
            if rb.direction == Direction.BULL:
                assert rb.wick_low < rb.wick_high
                assert rb.wick_high <= rb.body_low + 0.01

    def test_bear_rb_has_upper_wick(self, random_df):
        for rb in detect_rejection_blocks(random_df):
            if rb.direction == Direction.BEAR:
                assert rb.wick_high > rb.wick_low
                assert rb.wick_low >= rb.body_high - 0.01


# ── Propulsion Block ──────────────────────────────────────────────────────────

class TestPropulsion:
    def test_returns_list(self, random_df):
        assert isinstance(detect_propulsion_blocks(random_df), list)

    def test_propulsion_directions_match(self, random_df):
        for pb in detect_propulsion_blocks(random_df):
            assert pb.fvg.direction == pb.order_block.direction
            assert pb.direction == pb.fvg.direction

    def test_overlap_zone_valid(self, random_df):
        for pb in detect_propulsion_blocks(random_df):
            assert pb.high > pb.low
            assert pb.midpoint == pytest.approx((pb.high + pb.low) / 2, abs=0.01)


# ── Liquidity Void ────────────────────────────────────────────────────────────

class TestVoid:
    def test_body_size_above_threshold(self, random_df):
        voids = detect_liquidity_voids(random_df)
        if voids:
            avg_body = (random_df["close"] - random_df["open"]).abs().mean()
            for v in voids:
                assert v.body_size >= avg_body * 2 * 0.99  # slight tolerance

    def test_direction_matches_candle(self, random_df):
        for v in detect_liquidity_voids(random_df):
            if v.direction == Direction.BULL:
                assert v.close >= v.open
            else:
                assert v.close <= v.open
