"""
GoldbachICT Strategy Template.

Defines the full strategy DSL: dealing range parameters, signal thresholds,
trade rules, filters, and SMC confirmation settings.
"""

from __future__ import annotations

from dataclasses import dataclass, field


# ── Setup-to-Goldbach-level maps ──────────────────────────────────────────────
# Which level does each setup enter at?

BULL_LEVEL_MAP: dict[str, str] = {
    'OB':    'g11',  'FVG':  'g17',  'BR':   'g71',
    'EQ':    'g47',  'SR':   'g3',   'HIPPO':'g11',
    'OBx':   'g89',  'FVGx': 'g83',  'BRx':  'g29',
}
BEAR_LEVEL_MAP: dict[str, str] = {
    'OB':    'g89',  'FVG':  'g83',  'BR':   'g29',
    'EQ':    'g53',  'SR':   'g97',  'HIPPO':'g89',
    'OBx':   'g11',  'FVGx': 'g17',  'BRx':  'g71',
}

# Minimum % position in HTF range for zone confirmation
# (bull setups need price BELOW this; mirror setups ABOVE)
BULL_ZONE_THRESHOLD: dict[str, float] = {
    'OB': 20, 'FVG': 25, 'HIPPO': 15, 'SR': 10,
    'BR': 50,   # BR requires price > 50
    'EQ': 55,   # EQ requires 40 < price < 55
    'OBx': 80,  'FVGx': 75,  'BRx': 35,   # mirror: price > threshold
}
BEAR_ZONE_THRESHOLD: dict[str, float] = {
    'OB': 80, 'FVG': 75, 'HIPPO': 85, 'SR': 90,
    'BR': 50,   # BR requires price < 50
    'EQ': 45,   # EQ requires 45 < price < 60
    'OBx': 20,  'FVGx': 25,  'BRx': 65,   # mirror: price < threshold
}


@dataclass
class GoldbachICTTemplate:
    """
    Complete GoldbachICT strategy definition.

    Combines the Goldbach level-scoring model with SMC primitive
    confirmation for higher-conviction entries.
    """
    name: str = "GoldbachICT"

    # ── Dealing range ─────────────────────────────────────────────────────
    entry_po3:     float = 81.0    # ETF bracket size (points)
    htf_po3:       float = 243.0   # HTF bracket size (points)
    algo_lookback: int   = 20      # Momentum lookback (bars)
    tol_factor:    float = 0.004   # Proximity tolerance as fraction of ETF range

    # ── Signal threshold ──────────────────────────────────────────────────
    min_score: int = 7             # Minimum composite score to fire

    # ── Trade rules ───────────────────────────────────────────────────────
    stop_points:       float = 5.0
    target_points:     float = 10.0    # used only when use_level_targets=False
    cooldown_bars:     int   = 3       # Bars to skip after a fill

    # ── Level-to-level targets ─────────────────────────────────────────────
    use_level_targets: bool  = False   # Target next Goldbach level instead of fixed pts
    min_target_pts:    float = 25.0    # Minimum distance for level target

    # ── Prop firm daily management ─────────────────────────────────────────
    daily_target_pts:      float = 0.0   # Stop trading day once this PnL hit (0=disabled)
    daily_trailing_dd_pts: float = 0.0   # Trailing drawdown from daily high (0=disabled)

    # ── Filters ───────────────────────────────────────────────────────────
    use_orb_filter:    bool = True   # ORB direction filter (9:30–9:40 ET)
    use_goldbach_time: bool = True   # Goldbach time filter (:35 rule)
    use_kill_zone:     bool = False  # ICT kill zone overlay
    exclude_sr:        bool = True   # SR is discretionary — skip

    # ── SMC confirmation ──────────────────────────────────────────────────
    use_smc_confirmation: bool  = True   # Require FVG or OB near entry level
    smc_lookback_bars:    int   = 50     # Window (bars) to scan for primitives
    smc_buffer_pts:       float = 8.0   # Price buffer for proximity match
    require_structure:    bool  = True  # Require BOS or CHoCH in entry direction

    # ── Active setups ─────────────────────────────────────────────────────
    active_setups: list[str] = field(default_factory=lambda: [
        'OB', 'FVG', 'BR', 'EQ', 'HIPPO', 'OBx', 'FVGx', 'BRx',
    ])

    # ── Trifecta FVG-fill settings ─────────────────────────────────────────
    fvg_entry_at_ce:      bool  = False  # Stop at CE (midpoint) — tighter risk
    fvg_max_age_bars:     int   = 0      # Max bars since FVG formed (0 = no limit)
    min_fvg_pts:          float = 0.0    # Minimum FVG gap size in points (0 = no limit)
    require_htf_algo:     bool  = False  # Require slow (3× lookback) algo to agree
    active_trifecta_plans: list[str] = field(default_factory=lambda: [
        'extreme', 'liquidity', 'einstein', 'flow', 'rebalance',
    ])
