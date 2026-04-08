"""Tests for the Liquidity domain."""

import pandas as pd
import numpy as np
import pytest

from primitives.base import Direction
from primitives.liquidity.levels import detect_liquidity_levels, detect_equal_levels
from primitives.liquidity.sweep import detect_liquidity_sweeps, ReversalType
from primitives.liquidity.turtle_soup import detect_turtle_soup
from primitives.liquidity.judas import detect_judas_swings

from .conftest import make_ohlcv, make_trending_up


# ── Liquidity Levels ──────────────────────────────────────────────────────────

class TestLiquidityLevels:
    def test_returns_list(self, random_df):
        assert isinstance(detect_liquidity_levels(random_df), list)

    def test_bsl_is_bear_direction(self, random_df):
        levels = detect_liquidity_levels(random_df, min_touches=2)
        bsls = [l for l in levels if l.is_bsl]
        for bsl in bsls:
            assert bsl.direction == Direction.BEAR

    def test_ssl_is_bull_direction(self, random_df):
        levels = detect_liquidity_levels(random_df, min_touches=2)
        ssls = [l for l in levels if l.is_ssl]
        for ssl in ssls:
            assert ssl.direction == Direction.BULL

    def test_touch_count_minimum(self, random_df):
        levels = detect_liquidity_levels(random_df, min_touches=2)
        for lv in levels:
            assert lv.touch_count >= 2

    def test_confidence_in_range(self, random_df):
        for lv in detect_liquidity_levels(random_df):
            assert 0.0 <= lv.confidence <= 1.0


class TestEqualLevels:
    def test_returns_list(self, random_df):
        assert isinstance(detect_equal_levels(random_df), list)

    def test_count_minimum(self, random_df):
        for el in detect_equal_levels(random_df, min_count=2):
            assert el.count >= 2

    def test_eqh_is_bear_direction(self, random_df):
        for el in detect_equal_levels(random_df):
            if el.is_eqh:
                assert el.direction == Direction.BEAR


# ── Liquidity Sweep ───────────────────────────────────────────────────────────

class TestLiquiditySweep:
    def test_returns_list(self, random_df):
        assert isinstance(detect_liquidity_sweeps(random_df), list)

    def test_penetration_positive(self, random_df):
        for sweep in detect_liquidity_sweeps(random_df):
            assert sweep.penetration > 0

    def test_reversal_type_valid(self, random_df):
        for sweep in detect_liquidity_sweeps(random_df):
            assert sweep.reversal_type in list(ReversalType)

    def test_confidence_in_range(self, random_df):
        for sweep in detect_liquidity_sweeps(random_df):
            assert 0.0 <= sweep.confidence <= 1.0


# ── Turtle Soup ───────────────────────────────────────────────────────────────

class TestTurtleSoup:
    def test_returns_list(self, random_df):
        assert isinstance(detect_turtle_soup(random_df), list)

    def test_speed_within_threshold(self, random_df):
        for ts in detect_turtle_soup(random_df, max_reversal_bars=2):
            assert ts.reversal_speed_bars <= 2

    def test_confidence_geq_sweep(self, random_df):
        for ts in detect_turtle_soup(random_df):
            # TurtleSoup gets a confidence boost, so >= sweep confidence
            assert ts.confidence >= ts.sweep.confidence - 0.01

    def test_has_sweep(self, random_df):
        for ts in detect_turtle_soup(random_df):
            assert ts.sweep is not None


# ── Judas Swing ───────────────────────────────────────────────────────────────

class TestJudasSwing:
    def make_judas_df(self):
        """Create a DataFrame with a NY AM Judas Swing (fake high sweep then sell)."""
        ts = pd.date_range(
            "2026-01-02 08:00", periods=40, freq="5min", tz="America/New_York"
        )
        closes = [20000.0] * 40
        highs  = [20010.0] * 40
        lows   = [19990.0] * 40
        opens  = [20000.0] * 40

        # Prior session: high = 20020, low = 19980
        highs[3]  = 20020.0
        lows[5]   = 19980.0

        # At 9:30 (bar 18 = 09:30), fake sweep above prior high
        bar_930 = next(i for i, t in enumerate(ts) if t.hour == 9 and t.minute == 30)
        highs[bar_930]  = 20040.0  # above prior high 20020
        closes[bar_930] = 20015.0  # stays above prior high initially

        # 2 bars later: reversal below prior high
        rev_bar = bar_930 + 2
        if rev_bar < len(closes):
            closes[rev_bar] = 19995.0
            lows[rev_bar]   = 19990.0

        return pd.DataFrame({
            "timestamp": ts, "open": opens, "high": highs,
            "low": lows, "close": closes, "volume": [5000.0] * 40,
        })

    def test_returns_list(self):
        df = self.make_judas_df()
        result = detect_judas_swings(df, session="ny_am")
        assert isinstance(result, list)

    def test_real_direction_opposite_fake(self):
        df = self.make_judas_df()
        for js in detect_judas_swings(df, session="ny_am"):
            assert js.real_direction != js.fake_direction

    def test_invalid_session_raises(self, random_df):
        with pytest.raises(ValueError):
            detect_judas_swings(random_df, session="invalid_session")
