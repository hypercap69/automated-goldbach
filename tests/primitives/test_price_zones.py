"""Tests for the Price Zones domain."""

import pytest

from primitives.base import Direction
from primitives.price_zones.premium_discount import detect_premium_discount, Zone
from primitives.price_zones.ote import detect_ote_zones, compute_ote
from primitives.price_zones.ce import get_ce, get_ces
from primitives.price_zones.fiddy_band import get_fiddy_band, get_fiddy_bands
from primitives.pd_arrays.fvg import detect_fvg

from .conftest import make_ohlcv, make_trending_up, make_trending_down


# ── Premium / Discount ────────────────────────────────────────────────────────

class TestPremiumDiscount:
    def test_returns_detection(self, random_df):
        pd_zone = detect_premium_discount(random_df)
        assert pd_zone is not None

    def test_zone_is_valid_enum(self, random_df):
        assert detect_premium_discount(random_df).zone in list(Zone)

    def test_equilibrium_price_in_range(self, random_df):
        pd_zone = detect_premium_discount(random_df)
        assert pd_zone.range_low <= pd_zone.equilibrium <= pd_zone.range_high

    def test_uptrend_tends_premium(self):
        df = make_trending_up(n=80)
        pd_zone = detect_premium_discount(df)
        # Last bar of uptrend is near the top → likely premium
        assert pd_zone.zone in (Zone.PREMIUM, Zone.EQUILIBRIUM)

    def test_downtrend_tends_discount(self):
        df = make_trending_down(n=80)
        pd_zone = detect_premium_discount(df)
        assert pd_zone.zone in (Zone.DISCOUNT, Zone.EQUILIBRIUM)

    def test_confidence_in_range(self, random_df):
        pd_zone = detect_premium_discount(random_df)
        assert 0.0 <= pd_zone.confidence <= 1.0


# ── OTE ───────────────────────────────────────────────────────────────────────

class TestOTE:
    def test_returns_list(self, random_df):
        assert isinstance(detect_ote_zones(random_df), list)

    def test_zone_valid_range(self, random_df):
        for ote in detect_ote_zones(random_df):
            assert ote.zone_low < ote.zone_high

    def test_bull_ote_below_leg_high(self):
        ote = compute_ote(
            leg_high=20100, leg_low=20000,
            direction=Direction.BULL,
            timestamp=None, forming_bars=[],
        )
        # Bull OTE retraces DOWN from high
        assert ote.zone_high <= 20100
        assert ote.zone_low  >= 20000

    def test_bear_ote_above_leg_low(self):
        ote = compute_ote(
            leg_high=20100, leg_low=20000,
            direction=Direction.BEAR,
            timestamp=None, forming_bars=[],
        )
        # Bear OTE retraces UP from low
        assert ote.zone_low  >= 20000
        assert ote.zone_high <= 20100

    def test_fib_levels_ordered(self):
        ote = compute_ote(20100, 20000, Direction.BULL, None, [])
        # For bull OTE: fib_618 > fib_705 > fib_79 (retracements from high)
        assert ote.fib_618 > ote.fib_705 > ote.fib_79


# ── CE ────────────────────────────────────────────────────────────────────────

class TestCE:
    def test_ce_at_midpoint(self, random_df):
        fvgs = detect_fvg(random_df)
        for fvg in fvgs[:5]:
            ce = get_ce(fvg)
            assert ce.price_level == pytest.approx(fvg.midpoint, abs=0.01)

    def test_get_ces_returns_list(self, random_df):
        fvgs = detect_fvg(random_df)
        ces  = get_ces(fvgs)
        assert len(ces) == len(fvgs)

    def test_direction_inherited(self, random_df):
        fvgs = detect_fvg(random_df)
        for fvg in fvgs:
            ce = get_ce(fvg)
            assert ce.direction == fvg.direction


# ── Fiddy Band ────────────────────────────────────────────────────────────────

class TestFiddyBand:
    def test_band_contains_ce(self, random_df):
        fvgs = detect_fvg(random_df)
        for fvg in fvgs[:5]:
            fb = get_fiddy_band(fvg)
            assert fb.low <= fb.ce <= fb.high

    def test_band_within_array(self, random_df):
        fvgs = detect_fvg(random_df)
        for fvg in fvgs[:5]:
            fb = get_fiddy_band(fvg)
            assert fb.low  >= fvg.low  - 0.01
            assert fb.high <= fvg.high + 0.01

    def test_custom_band_pcts(self, random_df):
        fvgs = detect_fvg(random_df)
        if fvgs:
            fb = get_fiddy_band(fvgs[0], band_low_pct=0.30, band_high_pct=0.70)
            rng = fvgs[0].high - fvgs[0].low
            assert fb.low  == pytest.approx(fvgs[0].low  + rng * 0.30, abs=0.01)
            assert fb.high == pytest.approx(fvgs[0].low  + rng * 0.70, abs=0.01)

    def test_get_fiddy_bands_list(self, random_df):
        fvgs = detect_fvg(random_df)
        fbs  = get_fiddy_bands(fvgs)
        assert len(fbs) == len(fvgs)
