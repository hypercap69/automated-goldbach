"""
Algo Bias Determination.

Determines algo 1 (bull) or algo 2 (bear) for each bar based on
the bar's % position in the HTF dealing range combined with
short-term momentum.  Mirrors the Pine Script logic exactly.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_algo(
    df:         pd.DataFrame,
    entry_po3:  float = 81.0,
    lookback:   int   = 20,
) -> pd.DataFrame:
    """
    Add momentum and algo columns to df (copy).

    Adds: mom, m_up, m_dn, algo (1=bull / 2=bear).

    Requires: df must already have 'close' and 'pct' columns
              (run add_goldbach_columns first).
    """
    if 'pct' not in df.columns:
        raise ValueError("'pct' column missing — run add_goldbach_columns first")

    df = df.copy()
    tol = entry_po3 * 0.004
    at  = tol / entry_po3 * 100.0     # tolerance as % of range ≈ 0.4

    df['mom']  = df['close'] - df['close'].shift(lookback)
    df['m_up'] = (df['mom'] > 0).astype(int)
    df['m_dn'] = (df['mom'] < 0).astype(int)

    # Slow (HTF) momentum: 3× lookback for higher-timeframe bias gate
    htf_mom = df['close'] - df['close'].shift(lookback * 3)
    df['htf_algo'] = np.where(htf_mom > 0, 1, 2)

    p    = df['pct']
    m_up = df['mom'] > 0
    m_dn = df['mom'] < 0

    c1 = (p < 59 + at) & m_up & ~((p > 41 - at) & m_dn)
    c2 = (p > 41 - at) & m_dn & ~((p < 59 + at) & m_up)

    df['algo'] = np.where(c1, 1,
                 np.where(c2, 2,
                 np.where(df['m_up'] == 1, 1, 2)))
    return df


def compute_orb(df: pd.DataFrame) -> dict:
    """
    Compute Opening Range Breakout direction for each trading day.

    Returns dict: {date → 'high' | 'low' | 'neither'}
    """
    orb_by_date: dict = {}

    # Ensure we have hour/minute/date helpers
    ts = df.index if df.index.dtype != 'object' else pd.to_datetime(df.index)

    for date, day in df.groupby(ts.date):
        orb = day[(ts[day.index].hour == 9) &
                  (ts[day.index].minute.isin([30, 35, 40]))]
        if len(orb) == 0:
            orb_by_date[date] = 'neither'
            continue

        oh, ol = orb['high'].max(), orb['low'].min()
        post = day[(ts[day.index].hour > 9) |
                   ((ts[day.index].hour == 9) & (ts[day.index].minute >= 45))]

        direction = 'neither'
        for _, bar in post.iterrows():
            if bar['high'] > oh:
                direction = 'high'
                break
            elif bar['low'] < ol:
                direction = 'low'
                break

        orb_by_date[date] = direction

    return orb_by_date
