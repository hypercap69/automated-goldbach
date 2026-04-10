"""
Hybrid evaluator: GoldbachICT v1 + Trifecta FVG-fill.

Priority chain:
  1. GoldbachICT v1 (score≥7 + ORB) — high-conviction proximity entries
  2. Trifecta FVG-fill (CE stop, extreme+liquidity) — fills the rest of the day

v1 fires at most 1-2× per day with 75% WR.
Trifecta fills remaining capacity at 55-57% WR / 2:1 RR.
Combined target: 3-5 signals/day, blended WR ~63-65%.

Each signal carries its own stop_price and target_price, so the
backtester uses them directly (use_level_targets=False in hybrid template).
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from .evaluator import GoldbachICTEvaluator
from .trifecta_evaluator import TrifectaEvaluator


class HybridEvaluator:
    """
    Wraps a v1 and a Trifecta evaluator with v1 taking priority.

    Usage:
        v1_ev  = GoldbachICTEvaluator(v1_template)
        tri_ev = TrifectaEvaluator(tri_template)
        hybrid = HybridEvaluator(v1_ev, tri_ev)
        bt     = GoldbachICTBacktester(hybrid_template, evaluator=hybrid)
    """

    def __init__(
        self,
        v1_evaluator:       GoldbachICTEvaluator,
        trifecta_evaluator: TrifectaEvaluator,
    ):
        self.v1  = v1_evaluator
        self.tri = trifecta_evaluator

    def evaluate_bar(
        self,
        df:      pd.DataFrame,
        bar_idx: int,
        orb_dir: str = 'neither',
    ) -> Optional[object]:
        """
        Try v1 first; fall back to Trifecta if v1 doesn't fire.
        Returns the first signal found, or None.
        """
        sig = self.v1.evaluate_bar(df, bar_idx, orb_dir)
        if sig is not None:
            return sig
        return self.tri.evaluate_bar(df, bar_idx, orb_dir)
