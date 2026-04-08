"""Tests for the Time domain."""

import pytest
from datetime import datetime
from zoneinfo import ZoneInfo

from primitives.time.kill_zones import get_kill_zone_status, detect_kill_zone_bars
from primitives.time.macros import get_macro_status, detect_macro_bars
from primitives.time.silver_bullet import detect_silver_bullets
from primitives.time.goldbach import detect_goldbach_times
from primitives.time.amd import detect_amd, AMDPhase
from primitives.time.ipda import detect_ipda_ranges, IPDA_LOOKBACKS

from .conftest import make_ohlcv

ET = ZoneInfo("America/New_York")


# ── Kill Zones ────────────────────────────────────────────────────────────────

class TestKillZones:
    def test_ny_am_active_at_10am(self):
        dt = datetime(2026, 1, 2, 10, 0, tzinfo=ET)
        kz = get_kill_zone_status(dt, "ny_am")
        assert kz.is_active

    def test_ny_am_inactive_at_8am(self):
        dt = datetime(2026, 1, 2, 8, 0, tzinfo=ET)
        kz = get_kill_zone_status(dt, "ny_am")
        assert not kz.is_active

    def test_london_active_at_3am(self):
        dt = datetime(2026, 1, 2, 3, 0, tzinfo=ET)
        kz = get_kill_zone_status(dt, "london")
        assert kz.is_active

    def test_invalid_session_raises(self):
        dt = datetime(2026, 1, 2, 10, 0, tzinfo=ET)
        with pytest.raises(ValueError):
            get_kill_zone_status(dt, "invalid_session")

    def test_detect_bars_returns_list(self, random_df):
        result = detect_kill_zone_bars(random_df, session="ny_am")
        assert isinstance(result, list)

    def test_all_active_bars_in_window(self, random_df):
        bars = detect_kill_zone_bars(random_df, session="ny_am")
        for kz in bars:
            assert kz.is_active


# ── Macros ────────────────────────────────────────────────────────────────────

class TestMacros:
    def test_active_during_ny_am_open_macro(self):
        dt = datetime(2026, 1, 2, 9, 55, tzinfo=ET)
        macros = get_macro_status(dt)
        assert any(m.window_name == "ny_am_open" for m in macros)

    def test_inactive_outside_all_macros(self):
        dt = datetime(2026, 1, 2, 8, 0, tzinfo=ET)
        macros = get_macro_status(dt)
        assert len(macros) == 0

    def test_detect_bars_returns_list(self, random_df):
        assert isinstance(detect_macro_bars(random_df), list)


# ── Silver Bullet ─────────────────────────────────────────────────────────────

class TestSilverBullet:
    def test_returns_list(self, random_df):
        assert isinstance(detect_silver_bullets(random_df), list)

    def test_sb_has_fvg(self, random_df):
        for sb in detect_silver_bullets(random_df):
            assert sb.fvg is not None

    def test_entry_at_ce(self, random_df):
        for sb in detect_silver_bullets(random_df):
            assert sb.entry_level_ce == pytest.approx(sb.fvg.midpoint, abs=0.01)

    def test_confidence_boosted(self, random_df):
        for sb in detect_silver_bullets(random_df):
            assert sb.confidence >= sb.fvg.confidence - 0.01


# ── Goldbach Time ─────────────────────────────────────────────────────────────

class TestGoldbachTime:
    def test_returns_list(self, random_df):
        assert isinstance(detect_goldbach_times(random_df), list)

    def test_confidence_by_priority(self, random_df):
        from primitives.time.goldbach import GBPriority
        for gbt in detect_goldbach_times(random_df):
            if gbt.priority == GBPriority.P1:
                assert gbt.confidence >= 0.9
            elif gbt.priority == GBPriority.P4:
                assert gbt.confidence <= 0.5

    def test_all_have_rule(self, random_df):
        for gbt in detect_goldbach_times(random_df):
            assert gbt.rule in ("exact", "sum", "diff")


# ── AMD ───────────────────────────────────────────────────────────────────────

class TestAMD:
    def test_returns_list(self, random_df):
        assert isinstance(detect_amd(random_df), list)

    def test_phase_valid_enum(self, random_df):
        for amd in detect_amd(random_df):
            assert amd.phase in list(AMDPhase)

    def test_distribution_has_direction(self, random_df):
        for amd in detect_amd(random_df):
            if amd.phase == AMDPhase.DISTRIBUTION:
                assert amd.distribution_direction is not None

    def test_accum_range_valid(self, random_df):
        for amd in detect_amd(random_df):
            assert amd.accum_high >= amd.accum_low

    def test_confidence_increases_with_phase(self, random_df):
        """Distribution AMD should have higher confidence than Accumulation."""
        amds = detect_amd(random_df)
        dist  = [a for a in amds if a.phase == AMDPhase.DISTRIBUTION]
        accum = [a for a in amds if a.phase == AMDPhase.ACCUMULATION]
        if dist and accum:
            assert dist[0].confidence > accum[0].confidence


# ── IPDA ──────────────────────────────────────────────────────────────────────

class TestIPDA:
    def test_returns_three_ranges(self, random_df):
        ranges = detect_ipda_ranges(random_df)
        assert len(ranges) == 3

    def test_lookbacks_correct(self, random_df):
        ranges = detect_ipda_ranges(random_df)
        lookbacks = [r.lookback_days for r in ranges]
        assert sorted(lookbacks) == sorted(IPDA_LOOKBACKS)

    def test_arrays_are_list(self, random_df):
        for r in detect_ipda_ranges(random_df):
            assert isinstance(r.unmitigated_arrays, list)
