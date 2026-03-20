"""
Goldbach Time Filter Module.

Identifies valid trading times based on the Goldbach rule:
Time is valid when hour/minute combinations equal 35 (±1).
"""

from dataclasses import dataclass
from datetime import datetime, time
from typing import List, Optional
from zoneinfo import ZoneInfo

ZURICH_TZ = ZoneInfo("Europe/Zurich")
TARGET = 35
TOLERANCE = 1

# Full GB/CE tables (Zurich clock)
GB_TIMES = [3, 11, 17, 29, 41, 47, 53, 59, 71, 83, 97]
CE_TIMES = [7, 14, 23, 35, 44, 50, 56, 65, 77, 89]


@dataclass
class GoldbachTime:
    """Represents a valid Goldbach time."""

    hour: int
    minute: int
    rule: str  # 'exact', 'sum', or 'diff'
    value: int  # The calculated value (34, 35, or 36)

    def __str__(self) -> str:
        return f"{self.hour:02d}:{self.minute:02d} ({self.rule}={self.value})"

    def to_time(self) -> time:
        return time(hour=self.hour, minute=self.minute)


def is_goldbach_time(
    hour: int,
    minute: int,
    target: int = TARGET,
    tolerance: int = TOLERANCE,
) -> tuple[bool, Optional[str], Optional[int]]:
    """
    Check if a given hour:minute is a valid Goldbach time.

    Args:
        hour: Hour (0-23)
        minute: Minute (0-59)
        target: Target value (default 35)
        tolerance: Allowed deviation (default ±1)

    Returns:
        Tuple of (is_valid, rule_name, calculated_value)

    Examples:
        >>> is_goldbach_time(10, 35)
        (True, 'exact', 35)
        >>> is_goldbach_time(21, 14)
        (True, 'sum', 35)
        >>> is_goldbach_time(10, 45)
        (True, 'diff', 35)
        >>> is_goldbach_time(12, 00)
        (False, None, None)
    """
    min_val = target - tolerance
    max_val = target + tolerance

    # Rule 1: Exact :35 (or within tolerance)
    if min_val <= minute <= max_val:
        return True, "exact", minute

    # Rule 2: Hour + Minute = 35
    sum_val = hour + minute
    if min_val <= sum_val <= max_val:
        return True, "sum", sum_val

    # Rule 3: |Minute - Hour| = 35
    diff_val = abs(minute - hour)
    if min_val <= diff_val <= max_val:
        return True, "diff", diff_val

    return False, None, None


def is_time_for_values(
    hour: int,
    minute: int,
    values: list[int],
    tolerance: int = TOLERANCE,
) -> tuple[bool, Optional[int], Optional[str], Optional[int]]:
    """
    Check if a given hour:minute matches any value in a list.

    Returns:
        Tuple of (is_valid, matched_value, rule_name, calculated_value)
    """
    for value in values:
        is_valid, rule, calc = is_goldbach_time(
            hour,
            minute,
            target=value,
            tolerance=tolerance,
        )
        if is_valid:
            return True, value, rule, calc
    return False, None, None, None


def is_gb_time(
    hour: int,
    minute: int,
    tolerance: int = TOLERANCE,
) -> tuple[bool, Optional[int], Optional[str], Optional[int]]:
    """Check if time matches any GB time."""
    return is_time_for_values(hour, minute, GB_TIMES, tolerance)


def is_ce_time(
    hour: int,
    minute: int,
    tolerance: int = TOLERANCE,
) -> tuple[bool, Optional[int], Optional[str], Optional[int]]:
    """Check if time matches any CE time."""
    return is_time_for_values(hour, minute, CE_TIMES, tolerance)


def is_gb_or_ce_time(
    hour: int,
    minute: int,
    tolerance: int = TOLERANCE,
) -> tuple[bool, Optional[str], Optional[int], Optional[str], Optional[int]]:
    """
    Check if time matches any GB or CE time.

    Returns:
        Tuple of (is_valid, time_type, matched_value, rule_name, calculated_value)
    """
    is_valid, value, rule, calc = is_gb_time(hour, minute, tolerance)
    if is_valid:
        return True, "gb", value, rule, calc

    is_valid, value, rule, calc = is_ce_time(hour, minute, tolerance)
    if is_valid:
        return True, "ce", value, rule, calc

    return False, None, None, None, None


def get_goldbach_times_in_range(
    start_hour: int,
    start_minute: int,
    end_hour: int,
    end_minute: int,
) -> List[GoldbachTime]:
    """
    Get all Goldbach times within a time range.

    Args:
        start_hour: Start hour (0-23)
        start_minute: Start minute (0-59)
        end_hour: End hour (0-23)
        end_minute: End minute (0-59)

    Returns:
        List of GoldbachTime objects sorted chronologically.
    """
    results = []

    # Handle ranges that don't cross midnight
    current_hour = start_hour
    current_minute = start_minute

    while True:
        is_valid, rule, value = is_goldbach_time(current_hour, current_minute)
        if is_valid:
            results.append(
                GoldbachTime(
                    hour=current_hour,
                    minute=current_minute,
                    rule=rule,
                    value=value,
                )
            )

        # Increment minute
        current_minute += 1
        if current_minute >= 60:
            current_minute = 0
            current_hour += 1
            if current_hour >= 24:
                current_hour = 0

        # Check if we've reached the end
        if current_hour == end_hour and current_minute > end_minute:
            break
        if current_hour > end_hour and end_hour >= start_hour:
            break

    return results


# Session definitions (Zurich time)
SESSIONS = {
    "london": {"start": (8, 0), "end": (12, 0)},
    "ny_am": {"start": (14, 30), "end": (17, 0)},
    "ny_pm": {"start": (17, 0), "end": (21, 0)},
    "asia": {"start": (0, 0), "end": (8, 0)},
}


def get_session_goldbach_times(session: str) -> List[GoldbachTime]:
    """
    Get all Goldbach times for a named session.

    Args:
        session: Session name ('london', 'ny_am', 'ny_pm', 'asia')

    Returns:
        List of GoldbachTime objects for that session.

    Raises:
        ValueError: If session name is not recognized.
    """
    session = session.lower().replace(" ", "_")
    if session not in SESSIONS:
        raise ValueError(f"Unknown session: {session}. Valid: {list(SESSIONS.keys())}")

    config = SESSIONS[session]
    start_h, start_m = config["start"]
    end_h, end_m = config["end"]

    return get_goldbach_times_in_range(start_h, start_m, end_h, end_m)


def get_current_goldbach_status(
    dt: Optional[datetime] = None,
) -> tuple[bool, Optional[GoldbachTime]]:
    """
    Check if the current (or given) time is a Goldbach time.

    Args:
        dt: Datetime to check (default: now in Zurich timezone)

    Returns:
        Tuple of (is_goldbach, GoldbachTime or None)
    """
    if dt is None:
        dt = datetime.now(ZURICH_TZ)
    elif dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZURICH_TZ)

    is_valid, rule, value = is_goldbach_time(dt.hour, dt.minute)
    if is_valid:
        return True, GoldbachTime(
            hour=dt.hour,
            minute=dt.minute,
            rule=rule,
            value=value,
        )
    return False, None


def get_next_goldbach_time(
    dt: Optional[datetime] = None,
    session: Optional[str] = None,
) -> Optional[GoldbachTime]:
    """
    Get the next upcoming Goldbach time.

    Args:
        dt: Starting datetime (default: now in Zurich timezone)
        session: Optional session filter

    Returns:
        Next GoldbachTime or None if outside session.
    """
    if dt is None:
        dt = datetime.now(ZURICH_TZ)
    elif dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZURICH_TZ)

    # Search next 24 hours
    for minutes_ahead in range(1, 1440):
        check_minute = (dt.minute + minutes_ahead) % 60
        check_hour = (dt.hour + (dt.minute + minutes_ahead) // 60) % 24

        is_valid, rule, value = is_goldbach_time(check_hour, check_minute)
        if is_valid:
            gt = GoldbachTime(
                hour=check_hour,
                minute=check_minute,
                rule=rule,
                value=value,
            )

            # If session filter, check if in session
            if session:
                session_times = get_session_goldbach_times(session)
                if gt.to_time() in [s.to_time() for s in session_times]:
                    return gt
            else:
                return gt

    return None


def print_session_times(session: str) -> None:
    """Print all Goldbach times for a session."""
    times = get_session_goldbach_times(session)
    print(f"\n{session.upper()} Session Goldbach Times:")
    print("-" * 40)
    for gt in times:
        print(f"  {gt}")
    print(f"\nTotal: {len(times)} potential swing times")


if __name__ == "__main__":
    # Demo: Print Goldbach times for trading sessions
    print_session_times("london")
    print_session_times("ny_am")

    # Check current time
    is_gb, gt = get_current_goldbach_status()
    if is_gb:
        print(f"\nCurrent time IS a Goldbach time: {gt}")
    else:
        next_gt = get_next_goldbach_time()
        print(f"\nNext Goldbach time: {next_gt}")
