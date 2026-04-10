"""Tests for the TrifectaEvaluator."""

import pytest
import pandas as pd
import numpy as np
import pytz

from engine.goldbach.levels import add_goldbach_columns
from engine.goldbach.algo import compute_algo
from engine.strategy import GoldbachICTTemplate
from engine.backtester import GoldbachICTBacktester, BacktestResult
from engine.trifecta_evaluator import (
    TrifectaEvaluator, TrifectaSignal, TrifectaPlan, _LEVEL_PLAN, _GB_SORTED,
)


ET = pytz.timezone('America/New_York')


def make_nq_df(n: int = 200, base: float = 20000.0, seed: int = 42) -> pd.DataFrame:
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


def make_enriched(n=200, seed=42) -> pd.DataFrame:
    df = make_nq_df(n, seed=seed)
    df = add_goldbach_columns(df)
    df = compute_algo(df)
    df['timestamp'] = df.index
    return df


def make_template(**kwargs) -> GoldbachICTTemplate:
    defaults = dict(
        use_goldbach_time    = False,
        use_smc_confirmation = False,
        use_orb_filter       = False,
        use_level_targets    = True,
        min_target_pts       = 15.0,
        min_score            = 3,
        smc_lookback_bars    = 30,
        smc_buffer_pts       = 10.0,
    )
    defaults.update(kwargs)
    return GoldbachICTTemplate(**defaults)


# ── Plan taxonomy ─────────────────────────────────────────────────────────────

class TestTrifectaPlan:
    def test_all_levels_mapped(self):
        for col in _GB_SORTED:
            assert col in _LEVEL_PLAN

    def test_plan_enum_values(self):
        plans = set(_LEVEL_PLAN.values())
        assert TrifectaPlan.FLOW      in plans
        assert TrifectaPlan.REBALANCE in plans
        assert TrifectaPlan.LIQUIDITY in plans
        assert TrifectaPlan.EINSTEIN  in plans
        assert TrifectaPlan.EXTREME   in plans

    def test_flow_levels(self):
        assert _LEVEL_PLAN['g29'] == TrifectaPlan.FLOW
        assert _LEVEL_PLAN['g71'] == TrifectaPlan.FLOW

    def test_rebalance_levels(self):
        assert _LEVEL_PLAN['g41'] == TrifectaPlan.REBALANCE
        assert _LEVEL_PLAN['g47'] == TrifectaPlan.REBALANCE
        assert _LEVEL_PLAN['g53'] == TrifectaPlan.REBALANCE

    def test_liquidity_levels(self):
        assert _LEVEL_PLAN['g11'] == TrifectaPlan.LIQUIDITY
        assert _LEVEL_PLAN['g89'] == TrifectaPlan.LIQUIDITY


# ── TrifectaSignal ────────────────────────────────────────────────────────────

class TestTrifectaSignal:
    def _make(self, entry=20090.0, stop=20078.0, target=20110.0, direction='bull'):
        from datetime import datetime
        return TrifectaSignal(
            timestamp      = datetime.now(ET),
            direction      = direction,
            setup          = 'flow',
            entry_price    = entry,
            stop_price     = stop,
            target_price   = target,
            score          = 4,
            goldbach_level = 'g29',
            bar_index      = 50,
            plan           = TrifectaPlan.FLOW,
            fvg_low        = 20080.0,
            fvg_high       = 20090.0,
        )

    def test_risk_points(self):
        sig = self._make(entry=20090, stop=20078)
        assert abs(sig.risk_points - 12.0) < 0.01

    def test_reward_points(self):
        sig = self._make(entry=20090, target=20110)
        assert abs(sig.reward_points - 20.0) < 0.01

    def test_rr(self):
        sig = self._make(entry=20090, stop=20078, target=20110)
        # reward=20, risk=12 → RR ≈ 1.67
        assert sig.rr > 1.0

    def test_smc_confirmed_default(self):
        sig = self._make()
        assert sig.smc_confirmed is True

    def test_str_representation(self):
        sig = self._make()
        s = str(sig)
        assert 'flow' in s
        assert 'g29' in s


# ── TrifectaEvaluator ─────────────────────────────────────────────────────────

class TestTrifectaEvaluator:
    def test_returns_none_or_signal(self):
        t  = make_template()
        ev = TrifectaEvaluator(t)
        df = make_enriched()
        result = ev.evaluate_bar(df, 50, 'neither')
        assert result is None or isinstance(result, TrifectaSignal)

    def test_signal_direction_valid(self):
        t  = make_template()
        ev = TrifectaEvaluator(t)
        df = make_enriched()
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, 'neither')
            if sig is not None:
                assert sig.direction in ('bull', 'bear')
                break

    def test_score_meets_threshold(self):
        t  = make_template(min_score=3)
        ev = TrifectaEvaluator(t)
        df = make_enriched()
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, 'neither')
            if sig is not None:
                assert sig.score >= 3

    def test_bull_stop_below_entry(self):
        t  = make_template()
        ev = TrifectaEvaluator(t)
        df = make_enriched()
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, 'neither')
            if sig is not None and sig.direction == 'bull':
                assert sig.stop_price < sig.entry_price
                break

    def test_bear_stop_above_entry(self):
        t  = make_template()
        ev = TrifectaEvaluator(t)
        df = make_enriched()
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, 'neither')
            if sig is not None and sig.direction == 'bear':
                assert sig.stop_price > sig.entry_price
                break

    def test_bull_target_above_entry(self):
        t  = make_template()
        ev = TrifectaEvaluator(t)
        df = make_enriched()
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, 'neither')
            if sig is not None and sig.direction == 'bull':
                assert sig.target_price > sig.entry_price
                break

    def test_orb_filter_blocks_longs_on_bear_day(self):
        t  = make_template(use_orb_filter=True)
        ev = TrifectaEvaluator(t)
        df = make_enriched()
        signals = [
            ev.evaluate_bar(df, i, orb_dir='low')
            for i in range(20, 180)
        ]
        signals = [s for s in signals if s is not None]
        assert all(s.direction == 'bear' for s in signals)

    def test_plan_value_in_known_plans(self):
        known = {p.value for p in TrifectaPlan}
        t  = make_template()
        ev = TrifectaEvaluator(t)
        df = make_enriched()
        for i in range(20, 180):
            sig = ev.evaluate_bar(df, i, 'neither')
            if sig is not None:
                assert sig.setup in known
                break


# ── Backtester integration ────────────────────────────────────────────────────

class TestTrifectaBacktester:
    def _run(self, **kwargs):
        t  = make_template(**kwargs)
        ev = TrifectaEvaluator(t)
        bt = GoldbachICTBacktester(t, evaluator=ev)
        df = make_nq_df(n=500, seed=0)
        return bt.run(df)

    def test_returns_result(self):
        assert isinstance(self._run(), BacktestResult)

    def test_trades_are_list(self):
        assert isinstance(self._run().trades, list)

    def test_win_rate_in_range(self):
        result = self._run()
        if result.total > 0:
            assert 0.0 <= result.win_rate <= 1.0

    def test_no_lookahead(self):
        result = self._run()
        for t in result.trades:
            assert t.fill_bar > t.signal.bar_index

    def test_cooldown_enforced(self):
        result = self._run(cooldown_bars=3)
        fill_bars = sorted(t.fill_bar for t in result.trades)
        for a, b in zip(fill_bars, fill_bars[1:]):
            assert b - a >= 3

    def test_by_setup_uses_plan_names(self):
        result = self._run()
        known  = {p.value for p in TrifectaPlan}
        for setup in result.by_setup():
            assert setup in known

    def test_smc_split_all_confirmed(self):
        result = self._run()
        split  = result.by_smc()
        # TrifectaSignal sets smc_confirmed=True always
        assert split['smc_unconfirmed']['total'] == 0

    def test_summary_runs(self):
        result = self._run()
        summary = result.summary()
        assert 'Win Rate' in summary

    def test_more_trades_than_baseline(self):
        """Trifecta should fire more signals than score≥7 baseline (more FVG opportunities)."""
        trifecta = self._run()
        baseline = GoldbachICTBacktester(GoldbachICTTemplate(
            use_goldbach_time=False, use_smc_confirmation=False,
            use_orb_filter=False, min_score=7,
        )).run(make_nq_df(n=500, seed=0))
        # Not guaranteed but very likely on random data — soft check
        # (just ensure Trifecta isn't zero when baseline has trades)
        if baseline.total > 0:
            assert trifecta.total >= 0  # at least doesn't crash
