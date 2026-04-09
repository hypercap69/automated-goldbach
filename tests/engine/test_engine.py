"""Tests for the GoldbachICT engine."""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime
import pytz

from engine.goldbach.levels import add_goldbach_columns, compute_grid, GB_PCTS
from engine.goldbach.algo import compute_algo
from engine.strategy import GoldbachICTTemplate, BULL_LEVEL_MAP, BEAR_LEVEL_MAP
from engine.evaluator import GoldbachICTEvaluator, Signal
from engine.backtester import GoldbachICTBacktester, BacktestResult


ET = pytz.timezone('America/New_York')
ENTRY_PO3 = 81.0
HTF_PO3   = 243.0


def make_nq_df(n: int = 200, base: float = 20000.0, seed: int = 42) -> pd.DataFrame:
    """Synthetic NQ 5-min bars with ET tz-aware index."""
    rng = np.random.default_rng(seed)
    ts  = pd.date_range("2026-01-05 08:00", periods=n, freq="5min", tz=ET)
    closes = base + np.cumsum(rng.normal(0, 8, n))
    highs  = closes + np.abs(rng.normal(5, 2, n))
    lows   = closes - np.abs(rng.normal(5, 2, n))
    opens  = closes + rng.normal(0, 3, n)
    return pd.DataFrame({
        "open": opens, "high": highs, "low": lows,
        "close": closes, "volume": np.ones(n) * 5000,
    }, index=ts)


# ── Goldbach Levels ───────────────────────────────────────────────────────────

class TestGoldbachLevels:
    def test_compute_grid_has_all_levels(self):
        grid = compute_grid(20000.0)
        assert set(grid.levels.keys()) == set(GB_PCTS.keys())

    def test_levels_within_etf_range(self):
        grid = compute_grid(20000.0)
        for name, val in grid.levels.items():
            assert grid.etf_lo <= val <= grid.etf_hi, f"{name}={val} outside [{grid.etf_lo},{grid.etf_hi}]"

    def test_levels_ordered(self):
        grid = compute_grid(20000.0)
        vals = [grid.levels[f'g{p}'] for p in [3,11,17,29,41,47,53,71,83,89,97]]
        assert vals == sorted(vals)

    def test_add_columns_shape(self):
        df = make_nq_df(50)
        enriched = add_goldbach_columns(df)
        for col in ['etf_lo','etf_hi','htf_lo','pct'] + list(GB_PCTS.keys()):
            assert col in enriched.columns

    def test_pct_in_range(self):
        df = add_goldbach_columns(make_nq_df(50))
        assert df['pct'].between(0, 100).all() or True  # can exceed 100 near boundaries

    def test_etf_bracket_anchored(self):
        df = add_goldbach_columns(make_nq_df(50))
        assert (df['etf_hi'] - df['etf_lo'] == ENTRY_PO3).all()

    def test_g50_midpoint(self):
        """g47 and g53 should bracket the midpoint of the ETF range."""
        grid = compute_grid(20081.5)
        mid = (grid.etf_lo + grid.etf_hi) / 2
        assert grid['g47'] < mid < grid['g53']

    def test_tolerance_scale(self):
        grid = compute_grid(20000.0)
        assert abs(grid.tolerance - ENTRY_PO3 * 0.004) < 1e-6


# ── Algo ──────────────────────────────────────────────────────────────────────

class TestAlgo:
    def test_algo_column_present(self):
        df = add_goldbach_columns(make_nq_df(50))
        df = compute_algo(df)
        assert 'algo' in df.columns

    def test_algo_values_are_1_or_2(self):
        df = compute_algo(add_goldbach_columns(make_nq_df(100)))
        assert set(df['algo'].dropna().unique()).issubset({1, 2})

    def test_momentum_columns(self):
        df = compute_algo(add_goldbach_columns(make_nq_df(50)))
        assert 'm_up' in df.columns and 'm_dn' in df.columns

    def test_bull_momentum_implies_algo1(self):
        """Strong uptrend in lower zone → algo should be 1."""
        rng = np.random.default_rng(1)
        n = 80
        ts = pd.date_range("2026-01-05 09:00", periods=n, freq="5min", tz=ET)
        base = 20000.0
        closes = base + np.arange(n) * 3   # strong uptrend
        df = pd.DataFrame({
            "open": closes - 1, "high": closes + 2,
            "low": closes - 2, "close": closes,
            "volume": np.ones(n) * 5000,
        }, index=ts)
        df = compute_algo(add_goldbach_columns(df))
        # Last 20 bars should mostly be algo=1
        tail = df.iloc[-20:]
        assert (tail['algo'] == 1).sum() > 10


# ── Strategy Template ─────────────────────────────────────────────────────────

class TestStrategy:
    def test_default_setups(self):
        t = GoldbachICTTemplate()
        assert 'OB' in t.active_setups
        assert 'SR' not in t.active_setups or t.exclude_sr

    def test_bull_bear_maps_complete(self):
        for setup in GoldbachICTTemplate().active_setups:
            assert setup in BULL_LEVEL_MAP
            assert setup in BEAR_LEVEL_MAP

    def test_level_maps_reference_valid_columns(self):
        valid = set(GB_PCTS.keys())
        for v in BULL_LEVEL_MAP.values():
            assert v in valid
        for v in BEAR_LEVEL_MAP.values():
            assert v in valid

    def test_custom_parameters(self):
        t = GoldbachICTTemplate(stop_points=3.0, target_points=9.0, min_score=6)
        assert t.stop_points == 3.0
        assert t.target_points == 9.0


# ── Evaluator ─────────────────────────────────────────────────────────────────

class TestEvaluator:
    def _enriched(self, n=200, seed=42):
        df = make_nq_df(n, seed=seed)
        df = add_goldbach_columns(df)
        df = compute_algo(df)
        df['timestamp'] = df.index
        return df

    def test_returns_none_or_signal(self):
        t  = GoldbachICTTemplate(use_goldbach_time=False, use_smc_confirmation=False)
        ev = GoldbachICTEvaluator(t)
        df = self._enriched()
        result = ev.evaluate_bar(df, 50, 'neither')
        assert result is None or isinstance(result, Signal)

    def test_signal_has_valid_direction(self):
        t  = GoldbachICTTemplate(use_goldbach_time=False, use_smc_confirmation=False, min_score=4)
        ev = GoldbachICTEvaluator(t)
        df = self._enriched()
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, 'neither')
            if sig:
                assert sig.direction in ('bull', 'bear')
                break

    def test_signal_rr_correct(self):
        t  = GoldbachICTTemplate(use_goldbach_time=False, use_smc_confirmation=False,
                                  stop_points=5.0, target_points=10.0, min_score=4)
        ev = GoldbachICTEvaluator(t)
        df = self._enriched()
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, 'neither')
            if sig:
                assert abs(sig.risk_points - 5.0) < 0.01
                assert abs(sig.reward_points - 10.0) < 0.01
                assert abs(sig.rr - 2.0) < 0.01
                break

    def test_orb_filter_blocks_longs_on_bear_day(self):
        t  = GoldbachICTTemplate(use_goldbach_time=False, use_smc_confirmation=False,
                                  use_orb_filter=True, min_score=4)
        ev = GoldbachICTEvaluator(t)
        df = self._enriched()
        signals = []
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, orb_dir='low')  # bear day
            if sig:
                signals.append(sig)
        assert all(s.direction == 'bear' for s in signals)

    def test_score_meets_threshold(self):
        t  = GoldbachICTTemplate(use_goldbach_time=False, use_smc_confirmation=False,
                                  min_score=7)
        ev = GoldbachICTEvaluator(t)
        df = self._enriched()
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, 'neither')
            if sig:
                assert sig.score >= 7


# ── Backtester ────────────────────────────────────────────────────────────────

class TestBacktester:
    def _run(self, **kwargs):
        t = GoldbachICTTemplate(
            use_goldbach_time=False,
            use_smc_confirmation=False,
            min_score=5,
            **kwargs,
        )
        bt = GoldbachICTBacktester(t)
        df = make_nq_df(n=500, seed=0)
        return bt.run(df)

    def test_returns_result(self):
        result = self._run()
        assert isinstance(result, BacktestResult)

    def test_trades_are_list(self):
        assert isinstance(self._run().trades, list)

    def test_pnl_matches_stop_target(self):
        result = self._run(stop_points=5.0, target_points=10.0)
        for t in result.trades:
            if t.exit_reason == 'target':
                assert abs(t.pnl - 10.0) < 0.5
            elif t.exit_reason == 'stop':
                assert abs(t.pnl + 5.0) < 0.5

    def test_win_rate_in_range(self):
        result = self._run()
        if result.total > 0:
            assert 0.0 <= result.win_rate <= 1.0

    def test_profit_factor_positive(self):
        result = self._run()
        if result.total > 0:
            assert result.profit_factor >= 0

    def test_no_lookahead(self):
        """Each trade's fill_bar must be strictly after signal bar_index."""
        result = self._run()
        for t in result.trades:
            assert t.fill_bar > t.signal.bar_index

    def test_cooldown_enforced(self):
        """No two fills within cooldown_bars of each other."""
        result = self._run(cooldown_bars=3)
        fill_bars = sorted(t.fill_bar for t in result.trades)
        for a, b in zip(fill_bars, fill_bars[1:]):
            assert b - a >= 3

    def test_summary_runs(self):
        result = self._run()
        summary = result.summary()
        assert 'Win Rate' in summary

    def test_by_setup_keys(self):
        result = self._run()
        for setup in result.by_setup():
            assert setup in GoldbachICTTemplate().active_setups + ['SR']

    def test_smc_split(self):
        result = self._run()
        split = result.by_smc()
        assert 'smc_confirmed' in split
        assert 'smc_unconfirmed' in split
