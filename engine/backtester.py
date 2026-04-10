"""
Event-driven backtester for GoldbachICT strategies.

Design principles:
- Strict bar-by-bar processing — no look-ahead bias
- Signal fires on bar N, fill attempted on bar N+1 (limit order)
- Exit checked on every subsequent bar (stop or target hit intrabar)
- EOD forced close at 15:55 ET (last bar before 4pm)
- Cooldown enforced between fills
"""

from __future__ import annotations

import sys
import os
from dataclasses import dataclass, field
from typing import Optional

import pandas as pd
import pytz

from .goldbach.levels import add_goldbach_columns, GB_PCTS
from .goldbach.algo import compute_algo, compute_orb
from .strategy import GoldbachICTTemplate
from .evaluator import GoldbachICTEvaluator, Signal

# Goldbach levels in price order (low → high)
_GB_SORTED = ['g3','g11','g17','g29','g41','g47','g53','g71','g83','g89','g97']


def _level_target(direction: str, entry_price: float, row, min_pts: float) -> float:
    """
    Find the first Goldbach level at least min_pts away from entry_price.
    Uses the fill bar's Goldbach grid (row) to find the nearest valid level.
    Falls back to entry_price ± min_pts if no level qualifies.
    """
    if direction == 'bull':
        for lvl in _GB_SORTED:
            if float(row[lvl]) >= entry_price + min_pts:
                return float(row[lvl])
        return entry_price + min_pts
    else:
        for lvl in reversed(_GB_SORTED):
            if float(row[lvl]) <= entry_price - min_pts:
                return float(row[lvl])
        return entry_price - min_pts


ET = pytz.timezone('America/New_York')


# ── Trade record ──────────────────────────────────────────────────────────────

@dataclass
class Trade:
    signal:      Signal
    fill_price:  float
    fill_bar:    int
    fill_time:   object                # pandas Timestamp
    exit_price:  Optional[float] = None
    exit_bar:    Optional[int]   = None
    exit_time:   object          = None
    exit_reason: Optional[str]   = None  # 'target' | 'stop' | 'eod'

    @property
    def pnl(self) -> float:
        if self.exit_price is None:
            return 0.0
        if self.signal.direction == 'bull':
            return self.exit_price - self.fill_price
        return self.fill_price - self.exit_price

    @property
    def is_winner(self) -> bool:
        return self.pnl > 0

    @property
    def bars_held(self) -> Optional[int]:
        if self.exit_bar is None:
            return None
        return self.exit_bar - self.fill_bar

    def __str__(self) -> str:
        tag = "^" if self.signal.direction == 'bull' else "v"
        return (f"{tag} {self.signal.setup:<5} fill={self.fill_price:.2f} "
                f"exit={self.exit_price or '?':.2f} pnl={self.pnl:+.1f} "
                f"[{self.exit_reason}]")


# ── Daily stats record ────────────────────────────────────────────────────────

@dataclass
class DayStats:
    date:         object
    trades:       int   = 0
    pnl:          float = 0.0
    stopped_by:   str   = 'none'   # 'daily_target' | 'trailing_dd' | 'eod' | 'no_setup'

    @property
    def hit_target(self) -> bool:
        return self.stopped_by == 'daily_target'

    @property
    def hit_dd(self) -> bool:
        return self.stopped_by == 'trailing_dd'


# ── Result container ──────────────────────────────────────────────────────────

@dataclass
class BacktestResult:
    trades:    list[Trade]
    template:  GoldbachICTTemplate
    day_stats: list[DayStats] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.trades)

    @property
    def winners(self) -> int:
        return sum(1 for t in self.trades if t.is_winner)

    @property
    def win_rate(self) -> float:
        return self.winners / self.total if self.total else 0.0

    @property
    def total_pnl(self) -> float:
        return sum(t.pnl for t in self.trades)

    @property
    def profit_factor(self) -> float:
        gross_win  = sum(t.pnl for t in self.trades if t.pnl > 0)
        gross_loss = abs(sum(t.pnl for t in self.trades if t.pnl < 0))
        return gross_win / gross_loss if gross_loss else float('inf')

    @property
    def avg_win(self) -> float:
        wins = [t.pnl for t in self.trades if t.pnl > 0]
        return sum(wins) / len(wins) if wins else 0.0

    @property
    def avg_loss(self) -> float:
        losses = [t.pnl for t in self.trades if t.pnl < 0]
        return sum(losses) / len(losses) if losses else 0.0

    @property
    def expectancy(self) -> float:
        """Expected PnL per trade."""
        return self.total_pnl / self.total if self.total else 0.0

    def by_setup(self) -> dict:
        """Per-setup breakdown: {setup: {total, wins, pnl}}"""
        stats: dict = {}
        for t in self.trades:
            s = t.signal.setup
            if s not in stats:
                stats[s] = {'total': 0, 'wins': 0, 'pnl': 0.0}
            stats[s]['total'] += 1
            stats[s]['pnl']   += t.pnl
            if t.is_winner:
                stats[s]['wins'] += 1
        return stats

    def by_smc(self) -> dict:
        """Split confirmed vs unconfirmed SMC trades."""
        conf   = [t for t in self.trades if t.signal.smc_confirmed]
        unconf = [t for t in self.trades if not t.signal.smc_confirmed]

        def _stats(lst):
            if not lst:
                return {'total': 0, 'win_rate': 0.0, 'pnl': 0.0}
            wins = sum(1 for t in lst if t.is_winner)
            return {
                'total':    len(lst),
                'win_rate': wins / len(lst),
                'pnl':      sum(t.pnl for t in lst),
            }

        return {'smc_confirmed': _stats(conf), 'smc_unconfirmed': _stats(unconf)}

    # ── Equity / drawdown analytics ───────────────────────────────────────────

    def equity_curve(self) -> list[float]:
        """Cumulative daily PnL, one value per trading day."""
        cumulative, running = [], 0.0
        for d in self.day_stats:
            running += d.pnl
            cumulative.append(running)
        return cumulative

    def max_drawdown(self) -> float:
        """Peak-to-trough drawdown (pts) on the daily equity curve."""
        curve = self.equity_curve()
        if not curve:
            return 0.0
        peak = curve[0]
        max_dd = 0.0
        for v in curve:
            peak = max(peak, v)
            max_dd = max(max_dd, peak - v)
        return max_dd

    @property
    def win_days(self) -> int:
        return sum(1 for d in self.day_stats if d.pnl > 0)

    @property
    def loss_days(self) -> int:
        return sum(1 for d in self.day_stats if d.pnl < 0)

    @property
    def flat_days(self) -> int:
        return sum(1 for d in self.day_stats if d.pnl == 0)

    @property
    def best_day(self) -> float:
        return max((d.pnl for d in self.day_stats), default=0.0)

    @property
    def worst_day(self) -> float:
        return min((d.pnl for d in self.day_stats), default=0.0)

    def prop_summary(self, pts_per_contract: float = 5.0, contracts: int = 5) -> str:
        """Daily equity breakdown with prop-firm dollar conversion."""
        mult  = pts_per_contract * contracts
        curve = self.equity_curve()
        total_days = len(self.day_stats)
        if not total_days:
            return ""

        target_days   = sum(1 for d in self.day_stats if d.hit_target)
        dd_days       = sum(1 for d in self.day_stats if d.hit_dd)
        no_setup_days = sum(1 for d in self.day_stats if d.stopped_by == 'no_setup')
        avg_day_pnl   = sum(d.pnl for d in self.day_stats) / total_days
        max_dd        = self.max_drawdown()

        lines = [
            "",
            f"  === Prop Firm Analysis ({contracts} contracts, ${pts_per_contract}/pt) ===",
            f"  {'Trading days':25} {total_days:>4}",
            f"  {'Win days':25} {self.win_days:>4}  ({self.win_days/total_days:.0%})",
            f"  {'Loss days':25} {self.loss_days:>4}  ({self.loss_days/total_days:.0%})",
            f"  {'Days hit daily target':25} {target_days:>4}  ({target_days/total_days:.0%})",
            f"  {'Days stopped by DD':25} {dd_days:>4}  ({dd_days/total_days:.0%})",
            f"  {'Days no setup fired':25} {no_setup_days:>4}  ({no_setup_days/total_days:.0%})",
            f"  {'Best day':25} {self.best_day:>+7.1f} pts  (${self.best_day*mult:>+8,.0f})",
            f"  {'Worst day':25} {self.worst_day:>+7.1f} pts  (${self.worst_day*mult:>+8,.0f})",
            f"  {'Avg PnL per day':25} {avg_day_pnl:>+7.1f} pts  (${avg_day_pnl*mult:>+8,.0f})",
            f"  {'Max equity drawdown':25} {max_dd:>7.1f} pts  (${max_dd*mult:>8,.0f})",
            f"  {'Total PnL (60d)':25} {self.total_pnl:>+7.1f} pts  (${self.total_pnl*mult:>+8,.0f})",
            "",
            f"  {'Date':<12} {'Trades':>6} {'PnL':>8} {'$PnL':>9} {'Stopped by':<15}",
            f"  {'-'*55}",
        ]

        running = 0.0
        for d in self.day_stats:
            running += d.pnl
            lines.append(
                f"  {str(d.date):<12} {d.trades:>6} {d.pnl:>+8.1f}"
                f" {d.pnl*mult:>+9,.0f} {d.stopped_by:<15}"
            )

        lines.append(f"  {'-'*55}")
        lines.append(f"  {'Cumulative':>30} {running:>+8.1f} pts  (${running*mult:>+8,.0f})")
        return "\n".join(lines)

    def daily_summary(self) -> str:
        if not self.day_stats:
            return ""
        total_days    = len(self.day_stats)
        target_days   = sum(1 for d in self.day_stats if d.hit_target)
        dd_days       = sum(1 for d in self.day_stats if d.hit_dd)
        no_setup_days = sum(1 for d in self.day_stats if d.stopped_by == 'no_setup')
        avg_day_pnl   = sum(d.pnl for d in self.day_stats) / total_days if total_days else 0

        lines = [
            f"\n  Daily session breakdown ({total_days} trading days):",
            f"  {'Days hit target':25} {target_days:>4}  ({target_days/total_days:.0%})",
            f"  {'Days stopped by DD':25} {dd_days:>4}  ({dd_days/total_days:.0%})",
            f"  {'Days no setup fired':25} {no_setup_days:>4}  ({no_setup_days/total_days:.0%})",
            f"  {'Avg PnL per day':25} {avg_day_pnl:>+7.1f} pts",
            "",
            f"  {'Date':<12} {'Trades':>6} {'PnL':>8} {'Stopped by':<15}",
            f"  {'-'*45}",
        ]
        for d in self.day_stats:
            lines.append(
                f"  {str(d.date):<12} {d.trades:>6} {d.pnl:>+8.1f} {d.stopped_by:<15}"
            )
        return "\n".join(lines)

    def summary(self, verbose: bool = True) -> str:
        lines = [
            "=" * 54,
            f"  {self.template.name}  —  Backtest Results",
            "=" * 54,
            f"  Trades         : {self.total}",
            f"  Win Rate       : {self.win_rate:.1%}",
            f"  Total PnL      : {self.total_pnl:+.1f} pts",
            f"  Profit Factor  : {self.profit_factor:.2f}",
            f"  Avg Win        : {self.avg_win:+.1f} pts",
            f"  Avg Loss       : {self.avg_loss:+.1f} pts",
            f"  Expectancy     : {self.expectancy:+.2f} pts/trade",
        ]

        if verbose:
            lines.append("")
            lines.append(f"  {'Setup':<8} {'Trades':>6} {'WR':>7} {'PnL':>9}")
            lines.append(f"  {'-'*34}")
            for setup, s in sorted(self.by_setup().items(),
                                   key=lambda x: -x[1]['pnl']):
                wr = s['wins'] / s['total'] if s['total'] else 0
                lines.append(
                    f"  {setup:<8} {s['total']:>6} {wr:>7.1%} {s['pnl']:>9.1f}"
                )

            smc = self.by_smc()
            lines.append("")
            for label, s in smc.items():
                if s['total']:
                    lines.append(
                        f"  {label:<20} {s['total']:>3} trades  "
                        f"WR {s['win_rate']:.1%}  PnL {s['pnl']:+.1f}"
                    )

        if self.day_stats:
            lines.append(self.daily_summary())
        lines.append("=" * 54)
        return "\n".join(lines)


# ── Backtester ────────────────────────────────────────────────────────────────

class GoldbachICTBacktester:
    """
    Event-driven backtester for GoldbachICT strategies.

    Usage:
        bt = GoldbachICTBacktester(template)
        result = bt.run(df)
        print(result.summary())
    """

    def __init__(self, template: GoldbachICTTemplate, evaluator=None):
        self.t  = template
        self.ev = evaluator if evaluator is not None else GoldbachICTEvaluator(template)

    def run(self, df: pd.DataFrame) -> BacktestResult:
        """
        Run the backtest on an OHLCV DataFrame.

        df must have: open, high, low, close, volume columns.
        Index must be tz-aware (America/New_York preferred).
        """
        t = self.t

        # ── Enrich DataFrame ──────────────────────────────────────────────
        df = add_goldbach_columns(df, t.entry_po3, t.htf_po3)
        df = compute_algo(df, t.entry_po3, t.algo_lookback)

        # Ensure timestamp column exists
        if 'timestamp' not in df.columns:
            df = df.copy()
            df['timestamp'] = df.index

        # ── Session filter (8am–4pm ET) ───────────────────────────────────
        idx_et = df.index.tz_convert(ET) if df.index.tzinfo else df.index
        in_session = (idx_et.hour >= 8) & (idx_et.hour < 16)
        df = df[in_session].copy()
        idx_et = df.index.tz_convert(ET)

        # ── ORB direction per day ─────────────────────────────────────────
        dates      = idx_et.date
        orb_by_date = self._compute_orb(df, idx_et)

        # ── Main loop ─────────────────────────────────────────────────────
        trades:       list[Trade]    = []
        day_stats:    list[DayStats] = []
        pending:      Optional[Signal] = None
        position:     Optional[Trade]  = None
        cooldown_end: int = 0

        # Daily state
        current_date      = None
        day_pnl:    float = 0.0
        day_peak:   float = 0.0   # high water mark for trailing DD
        day_trades: int   = 0
        day_halted: bool  = False  # session stopped by target or DD
        day_closed: bool  = False  # day_stats entry already written

        def _close_day(date, reason):
            nonlocal day_closed
            if not day_closed:
                day_stats.append(DayStats(
                    date=date, trades=day_trades,
                    pnl=day_pnl, stopped_by=reason,
                ))
                day_closed = True

        for i in range(len(df)):
            bar    = df.iloc[i]
            bar_ts = idx_et[i]
            date   = dates[i]
            is_eod = (bar_ts.hour == 15 and bar_ts.minute >= 55) or bar_ts.hour >= 16

            # ── New day housekeeping ──────────────────────────────────────
            if date != current_date:
                if current_date is not None:
                    reason = 'eod' if day_trades > 0 else 'no_setup'
                    _close_day(current_date, reason)
                current_date = date
                day_pnl      = 0.0
                day_peak     = 0.0
                day_trades   = 0
                day_halted   = False
                day_closed   = False
                pending      = None

            orb_dir = orb_by_date.get(date, 'neither')

            # ── Skip halted sessions ──────────────────────────────────────
            if day_halted and position is None:
                continue

            # ── Manage open position ──────────────────────────────────────
            if position is not None:
                sig = position.signal

                hit_target = hit_stop = False
                if sig.direction == 'bull':
                    if bar['high'] >= sig.target_price:
                        hit_target = True; exit_px = sig.target_price
                    elif bar['low'] <= sig.stop_price:
                        hit_stop = True;   exit_px = sig.stop_price
                else:
                    if bar['low'] <= sig.target_price:
                        hit_target = True; exit_px = sig.target_price
                    elif bar['high'] >= sig.stop_price:
                        hit_stop = True;   exit_px = sig.stop_price

                if hit_target or hit_stop or is_eod:
                    if is_eod and not hit_target and not hit_stop:
                        exit_px = float(bar['close']); reason = 'eod'
                    else:
                        reason = 'target' if hit_target else 'stop'

                    position.exit_price  = exit_px
                    position.exit_bar    = i
                    position.exit_time   = bar_ts
                    position.exit_reason = reason
                    trades.append(position)

                    trade_pnl  = position.pnl
                    day_pnl   += trade_pnl
                    day_trades += 1
                    day_peak   = max(day_peak, day_pnl)
                    position   = None
                    cooldown_end = i + t.cooldown_bars

                    # ── Prop firm daily limits ────────────────────────────
                    if t.daily_target_pts > 0 and day_pnl >= t.daily_target_pts:
                        day_halted = True
                        _close_day(date, 'daily_target')
                        continue
                    if t.daily_trailing_dd_pts > 0 and (day_peak - day_pnl) >= t.daily_trailing_dd_pts:
                        day_halted = True
                        _close_day(date, 'trailing_dd')
                        continue

                continue

            # ── Attempt fill on pending signal ────────────────────────────
            if pending is not None:
                sig = pending
                touched = bar['low'] <= sig.entry_price <= bar['high']
                if touched:
                    # Compute target: level-to-level or fixed
                    if t.use_level_targets:
                        tgt = _level_target(
                            sig.direction, sig.entry_price,
                            bar, t.min_target_pts,
                        )
                        sig = Signal(
                            timestamp      = sig.timestamp,
                            direction      = sig.direction,
                            setup          = sig.setup,
                            entry_price    = sig.entry_price,
                            stop_price     = sig.stop_price,
                            target_price   = tgt,
                            score          = sig.score,
                            goldbach_level = sig.goldbach_level,
                            smc_confirmed  = sig.smc_confirmed,
                            bar_index      = sig.bar_index,
                        )
                    position = Trade(signal=sig, fill_price=sig.entry_price,
                                     fill_bar=i, fill_time=bar_ts)
                    pending  = None
                    continue
                else:
                    tol = t.entry_po3 * t.tol_factor * 3
                    if abs(bar['close'] - sig.entry_price) > tol or is_eod:
                        pending = None

            # ── Look for new signal ───────────────────────────────────────
            if position is None and i >= cooldown_end and not is_eod:
                sig = self.ev.evaluate_bar(df, i, orb_dir)
                if sig is not None:
                    if t.use_smc_confirmation and not sig.smc_confirmed:
                        continue
                    pending = sig

        # ── Force-close open position and last day ────────────────────────
        if position is not None:
            last_bar = df.iloc[-1]
            position.exit_price  = float(last_bar['close'])
            position.exit_bar    = len(df) - 1
            position.exit_time   = idx_et[-1]
            position.exit_reason = 'eod'
            day_pnl   += position.pnl
            day_trades += 1
            trades.append(position)

        if current_date is not None and not day_halted:
            reason = 'eod' if day_trades > 0 else 'no_setup'
            _close_day(current_date, reason)

        return BacktestResult(trades=trades, template=t, day_stats=day_stats)

    # ── ORB helper ────────────────────────────────────────────────────────────

    def _compute_orb(self, df: pd.DataFrame, idx_et) -> dict:
        """Compute ORB direction per date from the enriched df."""
        orb_by_date: dict = {}
        dates = idx_et.date

        for date in set(dates):
            day_mask = dates == date
            day      = df[day_mask]
            day_et   = idx_et[day_mask]

            orb_mask = (day_et.hour == 9) & (day_et.minute.isin([30, 35, 40]))
            orb_bars = day[orb_mask]

            if len(orb_bars) == 0:
                orb_by_date[date] = 'neither'
                continue

            oh, ol = orb_bars['high'].max(), orb_bars['low'].min()
            post_mask = (day_et.hour > 9) | ((day_et.hour == 9) & (day_et.minute >= 45))
            post = day[post_mask]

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
