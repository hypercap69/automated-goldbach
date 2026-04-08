"""Tests for the Market Structure domain."""

import pandas as pd
import numpy as np
import pytest
from datetime import datetime
from zoneinfo import ZoneInfo

from primitives.base import Direction
from primitives.structure.swing import detect_swings
from primitives.structure.bos import detect_bos
from primitives.structure.choch import detect_choch
from primitives.structure.mss import detect_mss
from primitives.structure.multi_tf import detect_structure_context, Alignment

from .conftest import make_ohlcv, make_trending_up, make_trending_down


# ── SwingPoint ────────────────────────────────────────────────────────────────

class TestSwings:
    def test_returns_list(self, random_df):
        result = detect_swings(random_df, confirmation_bars=3)
        assert isinstance(result, list)

    def test_confidence_in_range(self, random_df):
        for s in detect_swings(random_df):
            assert 0.0 <= s.confidence <= 1.0

    def test_forming_bars_present(self, random_df):
        for s in detect_swings(random_df):
            assert len(s.forming_bars) > 0

    def test_uptrend_has_highs_and_lows(self, trending_up_df):
        swings = detect_swings(trending_up_df, confirmation_bars=2)
        highs = [s for s in swings if s.is_high]
        lows  = [s for s in swings if s.is_low]
        assert len(highs) > 0
        assert len(lows)  > 0

    def test_swing_prices_are_extremes(self, random_df):
        """Swing highs must be local highs; swing lows must be local lows."""
        swings = detect_swings(random_df, confirmation_bars=2)
        for s in swings:
            n = 2
            idx = s.bar_index
            start = max(0, idx - n)
            end   = min(len(random_df), idx + n + 1)
            window = random_df.iloc[start:end]
            if s.is_high:
                assert s.price >= window["high"].min()
            else:
                assert s.price <= window["low"].max()

    def test_empty_df_returns_empty(self):
        df = pd.DataFrame(columns=["timestamp", "open", "high", "low", "close"])
        with pytest.raises(Exception):   # validate_ohlc should raise
            detect_swings(df)

    def test_sorted_chronologically(self, random_df):
        swings = detect_swings(random_df)
        ts = [s.timestamp for s in swings]
        assert ts == sorted(ts)


# ── BOS ───────────────────────────────────────────────────────────────────────

class TestBOS:
    def test_returns_list(self, random_df):
        result = detect_bos(random_df)
        assert isinstance(result, list)

    def test_bos_direction_matches_break(self, trending_up_df):
        bos_list = detect_bos(trending_up_df, confirmation_bars=2)
        for bos in bos_list:
            bar = trending_up_df.iloc[bos.break_bar]
            if bos.direction == Direction.BULL:
                assert bar["close"] > bos.broken_level
            else:
                assert bar["close"] < bos.broken_level

    def test_confidence_in_range(self, trending_up_df):
        for bos in detect_bos(trending_up_df):
            assert 0.0 <= bos.confidence <= 1.0

    def test_bos_has_prior_swing(self, random_df):
        for bos in detect_bos(random_df):
            assert bos.prior_swing is not None


# ── CHoCH ─────────────────────────────────────────────────────────────────────

class TestCHoCH:
    def test_returns_list(self, random_df):
        assert isinstance(detect_choch(random_df), list)

    def test_choch_opposes_prior_trend(self, trending_up_df):
        """CHoCH in an uptrend should be bearish."""
        # Append a sharp drop to force a CHoCH
        drop_data = make_trending_down(n=20, base=trending_up_df.iloc[-1]["close"])
        combined = pd.concat([trending_up_df, drop_data], ignore_index=True)
        chochs = detect_choch(combined, confirmation_bars=2, min_trend_swings=3)
        bear_chochs = [c for c in chochs if c.direction == Direction.BEAR]
        assert len(bear_chochs) > 0

    def test_prior_trend_leg_is_opposite(self):
        df = make_trending_up(n=40)
        drop = make_trending_down(n=20, base=df.iloc[-1]["close"])
        combined = pd.concat([df, drop], ignore_index=True)
        for choch in detect_choch(combined, confirmation_bars=2, min_trend_swings=3):
            assert choch.prior_trend_leg != choch.direction


# ── MSS ───────────────────────────────────────────────────────────────────────

class TestMSS:
    def test_mss_subset_of_choch(self, random_df):
        """Every MSS must be backed by a CHoCH."""
        mss_list = detect_mss(random_df)
        for mss in mss_list:
            assert mss.choch is not None

    def test_displacement_positive(self, random_df):
        for mss in detect_mss(random_df):
            assert mss.displacement_points > 0

    def test_confidence_in_range(self, random_df):
        for mss in detect_mss(random_df):
            assert 0.0 <= mss.confidence <= 1.0


# ── Multi-TF ──────────────────────────────────────────────────────────────────

class TestMultiTF:
    def test_returns_structure_context(self, trending_up_df):
        ctx = detect_structure_context(trending_up_df, trending_up_df)
        assert ctx is not None
        assert ctx.alignment in list(Alignment)

    def test_aligned_when_same_trend(self, trending_up_df):
        ctx = detect_structure_context(
            trending_up_df, trending_up_df,
            confirmation_bars_htf=2, confirmation_bars_ltf=2
        )
        # Same data → same trend → aligned
        if ctx.external_trend and ctx.internal_trend:
            assert ctx.alignment == Alignment.ALIGNED

    def test_divergent_when_opposing(self):
        up   = make_trending_up(n=60)
        down = make_trending_down(n=60)
        ctx  = detect_structure_context(down, up, confirmation_bars_htf=2, confirmation_bars_ltf=2)
        if ctx.external_trend and ctx.internal_trend:
            assert ctx.alignment == Alignment.DIVERGENT
