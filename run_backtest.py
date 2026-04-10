"""
GoldbachICT Engine — Prop Firm Scenario Analysis.

Runs the Trifecta CE strategy (best configuration) under three
prop firm constraint profiles and prints full equity breakdowns.

Prop firm model: 5 contracts, NQ ($5/pt/contract = $25/pt)
Target: 30-50 pts/day gross, trailing drawdown protection.

Run:
    python run_backtest.py
"""

import warnings
warnings.filterwarnings('ignore')

import yfinance as yf
import pytz

from engine.strategy import GoldbachICTTemplate
from engine.backtester import GoldbachICTBacktester
from engine.trifecta_evaluator import TrifectaEvaluator

ET = pytz.timezone('America/New_York')

CONTRACTS       = 5
PTS_PER_CONTRACT = 5.0   # NQ $5/pt/contract

# ── Download NQ data ──────────────────────────────────────────────────────────
print("Downloading NQ 5-min data (60 days)...")
raw = yf.download('NQ=F', period='60d', interval='5m', progress=False)
raw.columns = [c[0].lower() if isinstance(c, tuple) else c.lower()
               for c in raw.columns]
raw.index = raw.index.tz_convert(ET)
print(f"  {len(raw):,} bars  |  {raw.index[0].date()} to {raw.index[-1].date()}\n")


# ── Trifecta CE base parameters ───────────────────────────────────────────────
_BASE = dict(
    use_orb_filter          = True,
    use_smc_confirmation    = False,
    use_goldbach_time       = False,
    use_level_targets       = True,
    min_target_pts          = 15.0,
    min_score               = 3,
    smc_lookback_bars       = 30,
    smc_buffer_pts          = 10.0,
    fvg_entry_at_ce         = True,
    active_trifecta_plans   = ['extreme', 'liquidity'],
    cooldown_bars           = 3,
)

# ── Prop firm scenarios ───────────────────────────────────────────────────────
scenarios = [
    # ── Baseline: no daily limits (theoretical max) ───────────────────────────
    GoldbachICTTemplate(
        name                    = "No limits (theoretical max)",
        daily_target_pts        = 0.0,
        daily_trailing_dd_pts   = 0.0,
        **_BASE,
    ),
    # ── Scenario A: Loose — let winners run, wide DD ──────────────────────────
    GoldbachICTTemplate(
        name                    = "Scenario A: loose (target=50, DD=30)",
        daily_target_pts        = 50.0,
        daily_trailing_dd_pts   = 30.0,
        **_BASE,
    ),
    # ── Scenario B: Moderate — standard prop firm ─────────────────────────────
    GoldbachICTTemplate(
        name                    = "Scenario B: moderate (target=30, DD=20)",
        daily_target_pts        = 30.0,
        daily_trailing_dd_pts   = 20.0,
        **_BASE,
    ),
    # ── Scenario C: Tight — protect capital first ─────────────────────────────
    GoldbachICTTemplate(
        name                    = "Scenario C: tight (target=20, DD=15)",
        daily_target_pts        = 20.0,
        daily_trailing_dd_pts   = 15.0,
        **_BASE,
    ),
    # ── Scenario D: Target-only (no trailing DD) ──────────────────────────────
    GoldbachICTTemplate(
        name                    = "Scenario D: target only (target=30, no DD)",
        daily_target_pts        = 30.0,
        daily_trailing_dd_pts   = 0.0,
        **_BASE,
    ),
]

# ── Run ───────────────────────────────────────────────────────────────────────
for template in scenarios:
    ev     = TrifectaEvaluator(template)
    bt     = GoldbachICTBacktester(template, evaluator=ev)
    result = bt.run(raw)

    # Core trade stats (compact)
    print("=" * 60)
    print(f"  {template.name}")
    print("=" * 60)
    print(f"  Trades        : {result.total}  ({result.total/max(len(result.day_stats),1):.1f}/day)")
    print(f"  Win Rate      : {result.win_rate:.1%}")
    print(f"  Profit Factor : {result.profit_factor:.2f}")
    print(f"  Avg Win       : {result.avg_win:+.1f} pts")
    print(f"  Avg Loss      : {result.avg_loss:+.1f} pts")
    print(f"  Expectancy    : {result.expectancy:+.2f} pts/trade")

    # Prop firm analysis (full daily breakdown + equity metrics)
    print(result.prop_summary(pts_per_contract=PTS_PER_CONTRACT, contracts=CONTRACTS))
    print()
