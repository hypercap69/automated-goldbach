"""
Bar-by-bar signal evaluator.

For each bar, computes the Goldbach composite score for every active
setup, optionally validates with SMC primitives, and returns the
highest-scoring signal (or None if threshold not met).
"""

from __future__ import annotations

import sys
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import pandas as pd

# ── Goldbach engine imports ───────────────────────────────────────────────────
from .strategy import (
    GoldbachICTTemplate,
    BULL_LEVEL_MAP, BEAR_LEVEL_MAP,
    BULL_ZONE_THRESHOLD, BEAR_ZONE_THRESHOLD,
)

# ── SMC primitive imports ─────────────────────────────────────────────────────
from primitives.pd_arrays.fvg import detect_fvg
from primitives.pd_arrays.order_block import detect_order_blocks
from primitives.structure.bos import detect_bos
from primitives.structure.choch import detect_choch

# ── Goldbach time filter (reuse existing src/) ────────────────────────────────
_SRC = os.path.join(os.path.dirname(__file__), '..', 'src')
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
from goldbach_time import is_goldbach_time  # noqa: E402


# ── Signal dataclass ──────────────────────────────────────────────────────────

@dataclass
class Signal:
    """A trade signal produced by the GoldbachICT evaluator."""
    timestamp:      datetime
    direction:      str       # 'bull' | 'bear'
    setup:          str       # 'OB', 'FVG', 'BR', 'EQ', 'HIPPO', 'OBx', 'FVGx', 'BRx'
    entry_price:    float
    stop_price:     float
    target_price:   float
    score:          int
    goldbach_level: str       # e.g. 'g11'
    smc_confirmed:  bool
    bar_index:      int

    @property
    def risk_points(self) -> float:
        return abs(self.entry_price - self.stop_price)

    @property
    def reward_points(self) -> float:
        return abs(self.target_price - self.entry_price)

    @property
    def rr(self) -> float:
        return self.reward_points / self.risk_points if self.risk_points else 0.0

    def __str__(self) -> str:
        tag = "^" if self.direction == 'bull' else "v"
        return (f"{tag} {self.setup:<5} @ {self.entry_price:.2f} "
                f"SL {self.stop_price:.2f} TP {self.target_price:.2f} "
                f"score={self.score} smc={self.smc_confirmed}")


# ── Internal helpers ──────────────────────────────────────────────────────────

def _proximity_score(bar_extreme: float, level: float, tol: float) -> int:
    """Return 3/2/0 based on distance from level."""
    diff = abs(bar_extreme - level)
    if diff <= tol:
        return 3
    elif diff <= tol * 2:
        return 2
    return 0


def _zone_ok_bull(setup: str, pct: float) -> int:
    thr = BULL_ZONE_THRESHOLD[setup]
    if setup == 'EQ':
        return int(40 < pct < 55)
    if setup == 'BR':
        return int(pct > thr)
    if setup in ('OBx', 'FVGx'):
        return int(pct > thr)
    if setup == 'BRx':
        return int(pct < thr)
    # Standard bull setups: price should be in lower zone
    return int(pct < thr)


def _zone_ok_bear(setup: str, pct: float) -> int:
    thr = BEAR_ZONE_THRESHOLD[setup]
    if setup == 'EQ':
        return int(45 < pct < 60)
    if setup == 'BR':
        return int(pct < thr)
    if setup in ('OBx', 'FVGx'):
        return int(pct < thr)
    if setup == 'BRx':
        return int(pct > thr)
    # Standard bear setups: price should be in upper zone
    return int(pct > thr)


def _smc_primitive_present(
    window:     pd.DataFrame,
    direction:  str,
    level:      float,
    buffer:     float,
) -> bool:
    """Return True if an FVG or OB exists near the Goldbach level."""
    if len(window) < 5:
        return False
    try:
        fvgs = detect_fvg(window, min_gap_points=0.5)
        obs  = detect_order_blocks(window)
        if direction == 'bull':
            near_fvg = any(f.direction.value == 'bull' and
                           abs(f.low - level) <= buffer for f in fvgs)
            near_ob  = any(o.direction.value == 'bull' and
                           abs(o.low - level) <= buffer for o in obs)
        else:
            near_fvg = any(f.direction.value == 'bear' and
                           abs(f.high - level) <= buffer for f in fvgs)
            near_ob  = any(o.direction.value == 'bear' and
                           abs(o.high - level) <= buffer for o in obs)
        return near_fvg or near_ob
    except Exception:
        return False


def _structure_present(window: pd.DataFrame, direction: str) -> bool:
    """Return True if a recent BOS or CHoCH confirms the direction."""
    if len(window) < 10:
        return False
    try:
        bos    = detect_bos(window,   confirmation_bars=2)
        chochs = detect_choch(window, confirmation_bars=2, min_trend_swings=2)
        for b in bos[-3:]:
            if b.direction.value == direction:
                return True
        for c in chochs[-3:]:
            if c.direction.value == direction:
                return True
    except Exception:
        return False
    return False


def _goldbach_time_active(ts) -> bool:
    """Check if a bar's timestamp satisfies the Goldbach time rule."""
    try:
        h = ts.hour if hasattr(ts, 'hour') else ts.index.hour
        m = ts.minute if hasattr(ts, 'minute') else ts.index.minute
        valid, _, _ = is_goldbach_time(h, m)
        return bool(valid)
    except Exception:
        return True   # don't block if timestamp is unavailable


# ── Main evaluator class ──────────────────────────────────────────────────────

class GoldbachICTEvaluator:
    """
    Evaluates a single bar for GoldbachICT signals.

    Usage:
        ev = GoldbachICTEvaluator(template)
        signal = ev.evaluate_bar(enriched_df, bar_idx, orb_dir)
    """

    def __init__(self, template: GoldbachICTTemplate):
        self.t    = template
        self._tol = template.entry_po3 * template.tol_factor

    def evaluate_bar(
        self,
        df:       pd.DataFrame,
        bar_idx:  int,
        orb_dir:  str = 'neither',
    ) -> Optional[Signal]:
        """
        Evaluate bar at bar_idx in enriched df.

        df must have columns produced by add_goldbach_columns + compute_algo:
        close, high, low, open, timestamp (or tz-aware index),
        pct, algo, m_up, m_dn, g3..g97.
        """
        t   = self.t
        row = df.iloc[bar_idx]

        # ── Session / ORB filter ──────────────────────────────────────────
        longs_ok  = not (t.use_orb_filter and orb_dir == 'low')
        shorts_ok = not (t.use_orb_filter and orb_dir == 'high')
        if not longs_ok and not shorts_ok:
            return None

        algo = int(row['algo'])
        pct  = float(row['pct'])
        bc   = int(row['close'] > row['open'])
        sc   = int(row['close'] < row['open'])
        m_up = int(row['m_up'])
        m_dn = int(row['m_dn'])
        tol  = self._tol

        # Extract timestamp
        ts = row.get('timestamp', df.index[bar_idx]) if isinstance(row, pd.Series) and 'timestamp' in row.index else df.index[bar_idx]

        # ── Goldbach time filter ──────────────────────────────────────────
        if t.use_goldbach_time and not _goldbach_time_active(ts):
            return None

        best_score  = t.min_score - 1   # signal fires only if score > this
        best_signal: Optional[Signal] = None

        for setup in t.active_setups:
            if t.exclude_sr and setup == 'SR':
                continue

            # ── BULL ─────────────────────────────────────────────────────
            if longs_ok:
                lvl_col = BULL_LEVEL_MAP[setup]
                lvl     = float(row[lvl_col])
                prox    = _proximity_score(row['low'], lvl, tol)
                if prox > 0:
                    score = (prox
                             + 2 * int(algo == 1)
                             + bc + m_up
                             + _zone_ok_bull(setup, pct))
                    if score > best_score:
                        smc_ok = self._confirm_smc(df, bar_idx, 'bull', lvl)
                        best_signal = Signal(
                            timestamp    = ts,
                            direction    = 'bull',
                            setup        = setup,
                            entry_price  = lvl,
                            stop_price   = lvl - t.stop_points,
                            target_price = lvl + t.target_points,
                            score        = score,
                            goldbach_level = lvl_col,
                            smc_confirmed  = smc_ok,
                            bar_index      = bar_idx,
                        )
                        best_score = score

            # ── BEAR ─────────────────────────────────────────────────────
            if shorts_ok:
                lvl_col = BEAR_LEVEL_MAP[setup]
                lvl     = float(row[lvl_col])
                prox    = _proximity_score(row['high'], lvl, tol)
                if prox > 0:
                    score = (prox
                             + 2 * int(algo == 2)
                             + sc + m_dn
                             + _zone_ok_bear(setup, pct))
                    if score > best_score:
                        smc_ok = self._confirm_smc(df, bar_idx, 'bear', lvl)
                        best_signal = Signal(
                            timestamp    = ts,
                            direction    = 'bear',
                            setup        = setup,
                            entry_price  = lvl,
                            stop_price   = lvl + t.stop_points,
                            target_price = lvl - t.target_points,
                            score        = score,
                            goldbach_level = lvl_col,
                            smc_confirmed  = smc_ok,
                            bar_index      = bar_idx,
                        )
                        best_score = score

        return best_signal

    def _confirm_smc(
        self,
        df:        pd.DataFrame,
        bar_idx:   int,
        direction: str,
        level:     float,
    ) -> bool:
        """Run SMC confirmation checks on the lookback window."""
        t = self.t
        if not t.use_smc_confirmation:
            return True

        start  = max(0, bar_idx - t.smc_lookback_bars)
        window = df.iloc[start: bar_idx + 1]

        if not _smc_primitive_present(window, direction, level, t.smc_buffer_pts):
            return False
        if t.require_structure and not _structure_present(window, direction):
            return False
        return True
