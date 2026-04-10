"""
Trifecta FVG-Fill Evaluator.

Based on the Goldbach Trifecta trade plans:

  Extreme   — g3  / g97  — deep reversal at PO3 boundary
  Liquidity — g11 / g89  — liquidity sweep + return
  Einstein  — g17 / g83  — near-extreme gap fill
  Flow      — g29 / g71  — flow layer support/resistance
  Rebalance — g41 / g53  — outer rebalance zone (g47/g53 inner)

Entry     = FVG high (bull) or FVG low (bear) — first touch of the gap
Stop      = FVG low − 2 pts  (bull) / FVG high + 2 pts  (bear)
Target    = next Goldbach level ≥ min_target_pts away (level-to-level)

Compatible with GoldbachICTBacktester: pass evaluator= to __init__.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional

import pandas as pd

from .strategy import GoldbachICTTemplate
from primitives.pd_arrays.fvg import FVG, detect_fvg


# ── Goldbach levels, price-ordered ───────────────────────────────────────────
_GB_SORTED = ['g3', 'g11', 'g17', 'g29', 'g41', 'g47', 'g53', 'g71', 'g83', 'g89', 'g97']

# Fixed stop buffer beyond the FVG boundary (points)
_STOP_BUFFER = 2.0


# ── Trifecta plan taxonomy ────────────────────────────────────────────────────

class TrifectaPlan(Enum):
    EXTREME   = "extreme"    # g3  / g97
    LIQUIDITY = "liquidity"  # g11 / g89
    EINSTEIN  = "einstein"   # g17 / g83
    FLOW      = "flow"       # g29 / g71
    REBALANCE = "rebalance"  # g41 / g47 / g53


_LEVEL_PLAN: dict[str, TrifectaPlan] = {
    'g3':  TrifectaPlan.EXTREME,
    'g11': TrifectaPlan.LIQUIDITY,
    'g17': TrifectaPlan.EINSTEIN,
    'g29': TrifectaPlan.FLOW,
    'g41': TrifectaPlan.REBALANCE,
    'g47': TrifectaPlan.REBALANCE,
    'g53': TrifectaPlan.REBALANCE,
    'g71': TrifectaPlan.FLOW,
    'g83': TrifectaPlan.EINSTEIN,
    'g89': TrifectaPlan.LIQUIDITY,
    'g97': TrifectaPlan.EXTREME,
}


# ── Signal dataclass ──────────────────────────────────────────────────────────

@dataclass
class TrifectaSignal:
    """
    FVG-fill signal at a Goldbach level.

    Interface-compatible with Signal so GoldbachICTBacktester works
    without modification (all fields it reads are present).
    """
    timestamp:      datetime
    direction:      str           # 'bull' | 'bear'
    setup:          str           # plan.value — used by by_setup() reporting
    entry_price:    float         # FVG.high (bull) or FVG.low (bear)
    stop_price:     float         # FVG.low − buffer (bull) or FVG.high + buffer (bear)
    target_price:   float         # nearest Goldbach level ≥ min_target_pts away
    score:          int
    goldbach_level: str           # e.g. 'g29'
    smc_confirmed:  bool  = True  # FVG IS the confirmation — always True
    bar_index:      int   = 0
    plan:   TrifectaPlan  = TrifectaPlan.REBALANCE
    fvg_low:        float = 0.0
    fvg_high:       float = 0.0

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
        return (
            f"{tag} {self.plan.value:<10} [{self.goldbach_level}] "
            f"FVG[{self.fvg_low:.1f}–{self.fvg_high:.1f}] "
            f"entry={self.entry_price:.2f} SL={self.stop_price:.2f} "
            f"TP={self.target_price:.2f} score={self.score}"
        )


# ── Internal helpers ──────────────────────────────────────────────────────────

def _next_level(
    direction:   str,
    entry_price: float,
    row:         pd.Series,
    min_pts:     float,
) -> Optional[float]:
    """First Goldbach level at least min_pts beyond entry_price."""
    if direction == 'bull':
        for col in _GB_SORTED:
            val = float(row[col])
            if val >= entry_price + min_pts:
                return val
    else:
        for col in reversed(_GB_SORTED):
            val = float(row[col])
            if val <= entry_price - min_pts:
                return val
    return None


def _best_bull_fvg(
    fvgs:       list[FVG],
    level:      float,
    buffer:     float,
    max_age:    int,
    min_size:   float,
    window_len: int,
) -> Optional[FVG]:
    """Most recent bull FVG near the Goldbach level, passing age and size filters."""
    candidates = []
    for f in fvgs:
        if f.direction.value != 'bull':
            continue
        if not (abs(f.low - level) <= buffer or f.low <= level <= f.high):
            continue
        if min_size > 0 and f.size < min_size:
            continue
        if max_age > 0:
            age = window_len - 1 - f.forming_bars[1]
            if age > max_age:
                continue
        candidates.append(f)
    return candidates[-1] if candidates else None


def _best_bear_fvg(
    fvgs:       list[FVG],
    level:      float,
    buffer:     float,
    max_age:    int,
    min_size:   float,
    window_len: int,
) -> Optional[FVG]:
    """Most recent bear FVG near the Goldbach level, passing age and size filters."""
    candidates = []
    for f in fvgs:
        if f.direction.value != 'bear':
            continue
        if not (abs(f.high - level) <= buffer or f.low <= level <= f.high):
            continue
        if min_size > 0 and f.size < min_size:
            continue
        if max_age > 0:
            age = window_len - 1 - f.forming_bars[1]
            if age > max_age:
                continue
        candidates.append(f)
    return candidates[-1] if candidates else None


# ── Main evaluator class ──────────────────────────────────────────────────────

class TrifectaEvaluator:
    """
    Bar-by-bar evaluator using Trifecta FVG-fill entries at Goldbach levels.

    For each bar, scans every Goldbach level for a recent FVG.
    When price is positioned to retrace into the gap, fires a TrifectaSignal.

    Usage:
        ev = TrifectaEvaluator(template)
        bt = GoldbachICTBacktester(template, evaluator=ev)
        result = bt.run(df)
    """

    def __init__(self, template: GoldbachICTTemplate):
        self.t = template

    def evaluate_bar(
        self,
        df:      pd.DataFrame,
        bar_idx: int,
        orb_dir: str = 'neither',
    ) -> Optional[TrifectaSignal]:
        """
        Evaluate bar at bar_idx in enriched df.

        df must have Goldbach columns (g3..g97, etf_lo, etf_hi, pct, algo, m_up, m_dn).
        """
        t   = self.t
        row = df.iloc[bar_idx]

        # ── ORB direction filter ──────────────────────────────────────────────
        longs_ok  = not (t.use_orb_filter and orb_dir == 'low')
        shorts_ok = not (t.use_orb_filter and orb_dir == 'high')
        if not longs_ok and not shorts_ok:
            return None

        ts    = df.index[bar_idx]
        algo  = int(row['algo'])
        m_up  = int(row['m_up'])
        m_dn  = int(row['m_dn'])
        bc    = int(row['close'] > row['open'])
        sc    = int(row['close'] < row['open'])
        cur   = float(row['close'])
        mid   = float(row['etf_lo']) + (float(row['etf_hi']) - float(row['etf_lo'])) * 0.5

        # ── Detect FVGs in lookback window ────────────────────────────────────
        start  = max(0, bar_idx - t.smc_lookback_bars)
        window = df.iloc[start: bar_idx + 1]
        try:
            fvgs = detect_fvg(window, min_gap_points=0.5)
        except Exception:
            fvgs = []

        best_score:  int                       = t.min_score - 1
        best_signal: Optional[TrifectaSignal]  = None

        use_ce      = t.fvg_entry_at_ce
        max_age     = t.fvg_max_age_bars
        min_size    = t.min_fvg_pts
        active      = set(t.active_trifecta_plans)
        htf_algo    = int(row['htf_algo']) if 'htf_algo' in row.index else algo
        window_len  = len(window)

        for level_col in _GB_SORTED:
            level = float(row[level_col])
            plan  = _LEVEL_PLAN[level_col]

            if plan.value not in active:
                continue

            # ── BULL: FVG at lower Goldbach level ─────────────────────────────
            if longs_ok:
                fvg = _best_bull_fvg(fvgs, level, t.smc_buffer_pts,
                                     max_age, min_size, window_len)
                if fvg is not None and cur >= fvg.low:   # gap not yet mitigated
                    if t.require_htf_algo and htf_algo != 1:
                        pass
                    else:
                        entry = fvg.high
                        stop  = fvg.midpoint if use_ce else fvg.low - _STOP_BUFFER

                        tgt = _next_level('bull', entry, row, t.min_target_pts)
                        if tgt is not None:
                            score = (
                                2 * int(algo == 1)
                                + m_up
                                + bc
                                + int(level < mid)
                            )
                            if score > best_score:
                                best_signal = TrifectaSignal(
                                    timestamp      = ts,
                                    direction      = 'bull',
                                    setup          = plan.value,
                                    entry_price    = entry,
                                    stop_price     = stop,
                                    target_price   = tgt,
                                    score          = score,
                                    goldbach_level = level_col,
                                    bar_index      = bar_idx,
                                    plan           = plan,
                                    fvg_low        = fvg.low,
                                    fvg_high       = fvg.high,
                                )
                                best_score = score

            # ── BEAR: FVG at upper Goldbach level ─────────────────────────────
            if shorts_ok:
                fvg = _best_bear_fvg(fvgs, level, t.smc_buffer_pts,
                                     max_age, min_size, window_len)
                if fvg is not None and cur <= fvg.high:  # gap not yet mitigated
                    if t.require_htf_algo and htf_algo != 2:
                        pass
                    else:
                        entry = fvg.low
                        stop  = fvg.midpoint if use_ce else fvg.high + _STOP_BUFFER

                        tgt = _next_level('bear', entry, row, t.min_target_pts)
                        if tgt is not None:
                            score = (
                                2 * int(algo == 2)
                                + m_dn
                                + sc
                                + int(level > mid)
                            )
                            if score > best_score:
                                best_signal = TrifectaSignal(
                                    timestamp      = ts,
                                    direction      = 'bear',
                                    setup          = plan.value,
                                    entry_price    = entry,
                                    stop_price     = stop,
                                    target_price   = tgt,
                                    score          = score,
                                    goldbach_level = level_col,
                                    bar_index      = bar_idx,
                                    plan           = plan,
                                    fvg_low        = fvg.low,
                                    fvg_high       = fvg.high,
                                )
                                best_score = score

        return best_signal
