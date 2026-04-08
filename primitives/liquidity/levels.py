"""
Liquidity Level detection: BSL, SSL, EQH, EQL.

BSL (Buy-Side Liquidity):  Cluster of swing highs — resting sell stops above.
SSL (Sell-Side Liquidity): Cluster of swing lows  — resting buy stops below.
EQH (Equal Highs):         Two+ swing highs at nearly identical price — engineered liquidity.
EQL (Equal Lows):          Two+ swing lows  at nearly identical price — engineered liquidity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from primitives.base import Detection, Direction, validate_ohlc
from primitives.structure.swing import SwingPoint, detect_swings


@dataclass
class LiquidityLevel(Detection):
    """A cluster of swing points forming a liquidity pool."""
    direction:    Direction       # BEAR = BSL (above), BULL = SSL (below)
    price_level:  float           # Representative price of the pool
    touch_count:  int
    first_formed: datetime
    last_touched: datetime
    swing_points: list[SwingPoint] = field(default_factory=list)

    @property
    def is_bsl(self) -> bool:
        return self.direction == Direction.BEAR

    @property
    def is_ssl(self) -> bool:
        return self.direction == Direction.BULL


@dataclass
class EqualLevel(Detection):
    """Two or more swing points at nearly identical price — 'engineered' liquidity."""
    direction:    Direction       # BEAR = EQH (highs), BULL = EQL (lows)
    price_level:  float
    count:        int
    swing_points: list[SwingPoint] = field(default_factory=list)

    @property
    def is_eqh(self) -> bool:
        return self.direction == Direction.BEAR


def detect_liquidity_levels(
    df: pd.DataFrame,
    confirmation_bars: int = 3,
    cluster_tolerance: float = 0.0,  # 0 = auto (0.5× avg bar range)
    min_touches: int = 2,
    timeframe: str = "unknown",
) -> list[LiquidityLevel]:
    """
    Detect BSL and SSL clusters.

    Args:
        df:                  OHLC DataFrame.
        confirmation_bars:   Bars to confirm swing points.
        cluster_tolerance:   Price tolerance for grouping swings into a cluster.
                             If 0, defaults to 0.5× average bar range.
        min_touches:         Minimum swing points to form a liquidity level.
        timeframe:           Label for outputs.

    Returns:
        List of LiquidityLevel detections.
    """
    validate_ohlc(df)
    swings = detect_swings(df, confirmation_bars, timeframe)
    if not swings:
        return []

    avg_range = (df["high"] - df["low"]).mean()
    tol = cluster_tolerance if cluster_tolerance > 0 else avg_range * 0.5

    highs = [s for s in swings if s.is_high]
    lows  = [s for s in swings if s.is_low]
    results: list[LiquidityLevel] = []

    def cluster_points(points: list[SwingPoint], direction: Direction) -> list[LiquidityLevel]:
        clustered: list[LiquidityLevel] = []
        used = [False] * len(points)

        for i, p in enumerate(points):
            if used[i]:
                continue
            group = [p]
            used[i] = True
            for j, q in enumerate(points[i + 1:], i + 1):
                if not used[j] and abs(p.price - q.price) <= tol:
                    group.append(q)
                    used[j] = True

            if len(group) < min_touches:
                continue

            avg_price    = sum(s.price for s in group) / len(group)
            first_formed = min(s.timestamp for s in group)
            last_touched = max(s.timestamp for s in group)
            avg_conf     = sum(s.confidence for s in group) / len(group)

            clustered.append(LiquidityLevel(
                timestamp    = last_touched,
                confidence   = round(min(1.0, avg_conf + 0.1 * (len(group) - 1)), 3),
                forming_bars = [s.bar_index for s in group],
                timeframe    = timeframe,
                direction    = direction,
                price_level  = round(avg_price, 4),
                touch_count  = len(group),
                first_formed = first_formed,
                last_touched = last_touched,
                swing_points = group,
            ))
        return clustered

    results.extend(cluster_points(highs, Direction.BEAR))  # BSL
    results.extend(cluster_points(lows,  Direction.BULL))  # SSL
    results.sort(key=lambda x: x.price_level)
    return results


def detect_equal_levels(
    df: pd.DataFrame,
    confirmation_bars: int = 3,
    tolerance_ticks: float = 0.0,   # 0 = auto (0.25× avg bar range)
    min_count: int = 2,
    timeframe: str = "unknown",
) -> list[EqualLevel]:
    """
    Detect Equal Highs (EQH) and Equal Lows (EQL).

    Args:
        df:                OHLC DataFrame.
        confirmation_bars: Bars to confirm swing points.
        tolerance_ticks:   How close two highs/lows must be to count as "equal".
        min_count:         Minimum equal points (default 2).
        timeframe:         Label for outputs.

    Returns:
        List of EqualLevel detections.
    """
    validate_ohlc(df)
    swings = detect_swings(df, confirmation_bars, timeframe)
    if not swings:
        return []

    avg_range = (df["high"] - df["low"]).mean()
    tol = tolerance_ticks if tolerance_ticks > 0 else avg_range * 0.25

    highs = [s for s in swings if s.is_high]
    lows  = [s for s in swings if s.is_low]
    results: list[EqualLevel] = []

    def find_equal_groups(points: list[SwingPoint], direction: Direction) -> list[EqualLevel]:
        found: list[EqualLevel] = []
        used = [False] * len(points)

        for i, p in enumerate(points):
            if used[i]:
                continue
            group = [p]
            used[i] = True
            for j, q in enumerate(points[i + 1:], i + 1):
                if not used[j] and abs(p.price - q.price) <= tol:
                    group.append(q)
                    used[j] = True

            if len(group) < min_count:
                continue

            avg_price = sum(s.price for s in group) / len(group)
            last_ts   = max(s.timestamp for s in group)
            conf      = round(min(1.0, 0.6 + 0.1 * len(group)), 3)

            found.append(EqualLevel(
                timestamp    = last_ts,
                confidence   = conf,
                forming_bars = [s.bar_index for s in group],
                timeframe    = timeframe,
                direction    = direction,
                price_level  = round(avg_price, 4),
                count        = len(group),
                swing_points = group,
            ))
        return found

    results.extend(find_equal_groups(highs, Direction.BEAR))  # EQH
    results.extend(find_equal_groups(lows,  Direction.BULL))  # EQL
    results.sort(key=lambda x: x.timestamp)
    return results
