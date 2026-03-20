"""Tests for Goldbach time filter module."""

import pytest

from src.goldbach_time import (
    GoldbachTime,
    get_goldbach_times_in_range,
    get_session_goldbach_times,
    is_goldbach_time,
)


class TestIsGoldbachTime:
    """Tests for is_goldbach_time function."""

    def test_exact_35(self):
        """Test exact :35 minute."""
        is_valid, rule, value = is_goldbach_time(10, 35)
        assert is_valid is True
        assert rule == "exact"
        assert value == 35

    def test_exact_34_with_tolerance(self):
        """Test :34 minute (within tolerance)."""
        is_valid, rule, value = is_goldbach_time(10, 34)
        assert is_valid is True
        assert rule == "exact"
        assert value == 34

    def test_exact_36_with_tolerance(self):
        """Test :36 minute (within tolerance)."""
        is_valid, rule, value = is_goldbach_time(10, 36)
        assert is_valid is True
        assert rule == "exact"
        assert value == 36

    def test_sum_equals_35(self):
        """Test hour + minute = 35."""
        is_valid, rule, value = is_goldbach_time(21, 14)
        assert is_valid is True
        assert rule == "sum"
        assert value == 35

    def test_sum_equals_34(self):
        """Test hour + minute = 34 (within tolerance)."""
        is_valid, rule, value = is_goldbach_time(21, 13)
        assert is_valid is True
        assert rule == "sum"
        assert value == 34

    def test_diff_equals_35(self):
        """Test |minute - hour| = 35."""
        is_valid, rule, value = is_goldbach_time(10, 45)
        assert is_valid is True
        assert rule == "diff"
        assert value == 35

    def test_diff_equals_36(self):
        """Test |minute - hour| = 36 (within tolerance)."""
        is_valid, rule, value = is_goldbach_time(10, 46)
        assert is_valid is True
        assert rule == "diff"
        assert value == 36

    def test_invalid_time(self):
        """Test a time that doesn't match any rule."""
        is_valid, rule, value = is_goldbach_time(12, 0)
        assert is_valid is False
        assert rule is None
        assert value is None

    def test_boundary_cases(self):
        """Test boundary hour/minute values."""
        # Midnight
        is_valid, _, _ = is_goldbach_time(0, 35)
        assert is_valid is True

        # 23:xx
        is_valid, rule, value = is_goldbach_time(23, 12)
        assert is_valid is True
        assert rule == "sum"
        assert value == 35


class TestGoldbachTimesInRange:
    """Tests for get_goldbach_times_in_range function."""

    def test_one_hour_range(self):
        """Test getting times in a 1-hour range."""
        times = get_goldbach_times_in_range(10, 0, 11, 0)
        assert len(times) > 0
        # Should include 10:25, 10:35, 10:45 at minimum
        time_strs = [f"{t.hour:02d}:{t.minute:02d}" for t in times]
        assert "10:25" in time_strs  # 10+25=35
        assert "10:35" in time_strs  # exact
        assert "10:45" in time_strs  # 45-10=35

    def test_ny_am_range(self):
        """Test NY AM session range (14:30-17:00)."""
        times = get_goldbach_times_in_range(14, 30, 17, 0)
        assert len(times) >= 6  # At least a few per hour


class TestSessionGoldbachTimes:
    """Tests for get_session_goldbach_times function."""

    def test_london_session(self):
        """Test London session times."""
        times = get_session_goldbach_times("london")
        assert len(times) > 0

        # Verify all times are within session (08:00-12:00)
        for t in times:
            assert 8 <= t.hour < 12 or (t.hour == 12 and t.minute == 0)

    def test_ny_am_session(self):
        """Test NY AM session times."""
        times = get_session_goldbach_times("ny_am")
        assert len(times) > 0

        # Verify all times are within session (14:30-17:00)
        for t in times:
            if t.hour == 14:
                assert t.minute >= 30
            elif t.hour == 17:
                assert t.minute == 0
            else:
                assert 14 < t.hour < 17

    def test_invalid_session(self):
        """Test invalid session name raises error."""
        with pytest.raises(ValueError):
            get_session_goldbach_times("invalid_session")

    def test_session_name_normalization(self):
        """Test session names are normalized."""
        times1 = get_session_goldbach_times("NY_AM")
        times2 = get_session_goldbach_times("ny_am")
        times3 = get_session_goldbach_times("ny am")

        assert len(times1) == len(times2) == len(times3)


class TestGoldbachTimeClass:
    """Tests for GoldbachTime dataclass."""

    def test_str_representation(self):
        """Test string representation."""
        gt = GoldbachTime(hour=21, minute=14, rule="sum", value=35)
        assert str(gt) == "21:14 (sum=35)"

    def test_to_time(self):
        """Test conversion to time object."""
        gt = GoldbachTime(hour=10, minute=35, rule="exact", value=35)
        t = gt.to_time()
        assert t.hour == 10
        assert t.minute == 35
