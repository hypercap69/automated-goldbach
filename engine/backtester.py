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

from .goldbach.levels import add_goldbach_columns
from .goldbach.algo import compute_algo, compute_orb
from .strategy import GoldbachICTTemplate
from .evaluator import GoldbachICTEvaluator, Signal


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


# ── Result container ──────────────────────────────────────────────────────────

@dataclass
class BacktestResult:
    trades:   list[Trade]
    template: GoldbachICTTemplate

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

    def __init__(self, template: GoldbachICTTemplate):
        self.t  = template
        self.ev = GoldbachICTEvaluator(template)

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
        trades:       list[Trade] = []
        pending:      Optional[Signal] = None   # signal waiting for fill
        position:     Optional[Trade]  = None   # open trade
        cooldown_end: int = 0

        for i in range(len(df)):
            bar       = df.iloc[i]
            bar_ts    = idx_et[i]
            date      = dates[i]
            orb_dir   = orb_by_date.get(date, 'neither')
            is_eod    = (bar_ts.hour == 15 and bar_ts.minute >= 55) or bar_ts.hour >= 16

            # ── Manage open position ──────────────────────────────────────
            if position is not None:
                sig  = position.signal
                fill = position.fill_price

                hit_target = hit_stop = False
                if sig.direction == 'bull':
                    if bar['high'] >= sig.target_price:
                        hit_target = True
                        exit_px = sig.target_price
                    elif bar['low'] <= sig.stop_price:
                        hit_stop = True
                        exit_px = sig.stop_price
                else:
                    if bar['low'] <= sig.target_price:
                        hit_target = True
                        exit_px = sig.target_price
                    elif bar['high'] >= sig.stop_price:
                        hit_stop = True
                        exit_px = sig.stop_price

                if hit_target or hit_stop or is_eod:
                    if is_eod and not hit_target and not hit_stop:
                        exit_px = float(bar['close'])
                        reason  = 'eod'
                    else:
                        reason = 'target' if hit_target else 'stop'
                    position.exit_price  = exit_px
                    position.exit_bar    = i
                    position.exit_time   = bar_ts
                    position.exit_reason = reason
                    trades.append(position)
                    position     = None
                    cooldown_end = i + t.cooldown_bars
                continue  # don't look for new entry while in trade

            # ── Attempt fill on pending signal ────────────────────────────
            if pending is not None:
                sig = pending
                # Limit fill: bar must touch the entry level
                if sig.direction == 'bull' and bar['low'] <= sig.entry_price <= bar['high']:
                    position = Trade(
                        signal=sig,
                        fill_price=sig.entry_price,
                        fill_bar=i,
                        fill_time=bar_ts,
                    )
                elif sig.direction == 'bear' and bar['low'] <= sig.entry_price <= bar['high']:
                    position = Trade(
                        signal=sig,
                        fill_price=sig.entry_price,
                        fill_bar=i,
                        fill_time=bar_ts,
                    )
                # Cancel pending if price moves far away (gap > 3×tol) or EOD
                else:
                    tol = t.entry_po3 * t.tol_factor * 3
                    if (abs(bar['close'] - sig.entry_price) > tol) or is_eod:
                        pending = None
                if position:
                    pending = None
                    continue

            # ── Look for new signal ───────────────────────────────────────
            if position is None and i >= cooldown_end and not is_eod:
                sig = self.ev.evaluate_bar(df, i, orb_dir)
                if sig is not None:
                    # If SMC confirmation required, skip unconfirmed signals
                    if t.use_smc_confirmation and not sig.smc_confirmed:
                        continue
                    pending = sig

        # ── Force-close any still-open position at end of data ────────────
        if position is not None:
            last_bar = df.iloc[-1]
            position.exit_price  = float(last_bar['close'])
            position.exit_bar    = len(df) - 1
            position.exit_time   = idx_et[-1]
            position.exit_reason = 'eod'
            trades.append(position)

        return BacktestResult(trades=trades, template=t)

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
