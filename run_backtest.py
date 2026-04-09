"""
GoldbachICT Engine — Quick backtest runner.

Downloads 60 days of NQ 5-min data via yfinance and runs four variants:
  1. Goldbach only          (no SMC confirmation)
  2. Goldbach + SMC FVG/OB  (require primitive at level, no structure)
  3. Goldbach + structure   (require BOS/CHoCH, no primitive)
  4. Full GoldbachICT       (both primitive + structure confirmation)

Run:
    python run_backtest.py
"""

import warnings
warnings.filterwarnings('ignore')

import yfinance as yf
import pytz

from engine.strategy import GoldbachICTTemplate
from engine.backtester import GoldbachICTBacktester

ET = pytz.timezone('America/New_York')

# ── Download NQ data ──────────────────────────────────────────────────────────
print("Downloading NQ 5-min data (60 days)...")
raw = yf.download('NQ=F', period='60d', interval='5m', progress=False)
raw.columns = [c[0].lower() if isinstance(c, tuple) else c.lower()
               for c in raw.columns]
raw.index = raw.index.tz_convert(ET)
print(f"  {len(raw):,} bars  |  {raw.index[0].date()} to {raw.index[-1].date()}\n")


# ── Variant definitions ───────────────────────────────────────────────────────
variants = [
    # ── Baseline ──────────────────────────────────────────────────────────
    GoldbachICTTemplate(
        name                 = "Baseline (Goldbach only)",
        use_orb_filter       = False,
        use_smc_confirmation = False,
        use_goldbach_time    = False,
        min_score            = 5,
    ),
    # ── v1: Selected strategy — score 7 + ORB ─────────────────────────────
    GoldbachICTTemplate(
        name                 = "GoldbachICT v1 [SELECTED]",
        use_orb_filter       = True,
        use_smc_confirmation = False,
        use_goldbach_time    = False,
        min_score            = 7,
        # Score 7 + ORB filter: 75% WR, PF 6.0, 32 trades / 60 days
    ),
    # ── v1b: v1 without EQ (80% WR, fewer trades) ─────────────────────────
    GoldbachICTTemplate(
        name                 = "GoldbachICT v1b (no EQ)",
        use_orb_filter       = True,
        use_smc_confirmation = False,
        use_goldbach_time    = False,
        min_score            = 7,
        active_setups        = ['OB','FVG','BR','OBx','FVGx','BRx','HIPPO'],
        # EQ removed: 80% WR, PF 8.0, ~25 trades / 60 days
    ),
]

# ── Run each variant ──────────────────────────────────────────────────────────
for template in variants:
    bt     = GoldbachICTBacktester(template)
    result = bt.run(raw)
    print(result.summary())
    print()
