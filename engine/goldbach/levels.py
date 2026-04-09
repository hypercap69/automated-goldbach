"""
Goldbach Price Level Grid.

Computes the dynamic Goldbach grid from the ETF dealing range that
brackets the current close price.  The grid is re-anchored on every
bar as price moves between 81-point brackets.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

# Goldbach prime-% levels (same as Pine Script / backtest.py)
GB_PCTS: dict[str, int] = {
    'g3':  3,  'g11': 11, 'g17': 17,
    'g29': 29, 'g41': 41, 'g47': 47,
    'g53': 53, 'g71': 71, 'g83': 83,
    'g89': 89, 'g97': 97,
}


@dataclass(frozen=True)
class GoldbachGrid:
    """Goldbach level grid for a single bar."""
    etf_lo:  float
    etf_hi:  float
    htf_lo:  float
    pct:     float          # % position in HTF (243pt) range
    levels:  dict[str, float]

    def __getitem__(self, name: str) -> float:
        return self.levels[name]

    @property
    def tolerance(self) -> float:
        """Entry proximity tolerance (0.4% of ETF range)."""
        return (self.etf_hi - self.etf_lo) * 0.004

    @property
    def range_pts(self) -> float:
        return self.etf_hi - self.etf_lo


def compute_grid(
    close: float,
    entry_po3: float = 81.0,
    htf_po3:   float = 243.0,
) -> GoldbachGrid:
    """Compute the Goldbach grid for a single close price."""
    etf_lo = (close // entry_po3) * entry_po3
    etf_hi = etf_lo + entry_po3
    htf_lo = (close // htf_po3) * htf_po3
    pct    = (close - htf_lo) / htf_po3 * 100.0
    rng    = etf_hi - etf_lo

    levels = {name: etf_lo + rng * pct_val / 100.0
              for name, pct_val in GB_PCTS.items()}

    return GoldbachGrid(etf_lo=etf_lo, etf_hi=etf_hi,
                        htf_lo=htf_lo, pct=pct, levels=levels)


def add_goldbach_columns(
    df:         pd.DataFrame,
    entry_po3:  float = 81.0,
    htf_po3:    float = 243.0,
) -> pd.DataFrame:
    """
    Vectorised: add Goldbach level columns to a DataFrame in-place copy.

    Adds columns: etf_lo, etf_hi, htf_lo, pct, g3, g11, g17, g29, g41,
                  g47, g53, g71, g83, g89, g97
    """
    df = df.copy()
    df['etf_lo'] = (df['close'] // entry_po3) * entry_po3
    df['etf_hi'] = df['etf_lo'] + entry_po3
    df['htf_lo'] = (df['close'] // htf_po3)   * htf_po3
    df['pct']    = (df['close'] - df['htf_lo']) / htf_po3 * 100.0

    rng = df['etf_hi'] - df['etf_lo']
    for name, pct_val in GB_PCTS.items():
        df[name] = df['etf_lo'] + rng * pct_val / 100.0

    return df
