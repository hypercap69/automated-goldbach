"""Deterministic backtest engine for Goldbach signals."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass
class BacktestConfig:
    initial_balance: float = 100000.0
    commission_per_trade: float = 2.5
    slippage_points: float = 0.5
    max_holding_bars: int = 20


@dataclass
class Trade:
    entry_time: str
    exit_time: str
    direction: str
    entry_price: float
    exit_price: float
    stop_price: float
    target_price: float
    pnl_points: float
    pnl_cash: float
    outcome: str


def _exit_trade(direction: str, entry_idx: int, stop: float, target: float, bars: pd.DataFrame) -> tuple[int, float, str]:
    end_idx = min(entry_idx + 1 + len(bars), len(bars))
    for i in range(entry_idx + 1, end_idx):
        bar = bars.iloc[i]
        if direction == "long":
            if float(bar["low"]) <= stop:
                return i, stop, "stop"
            if float(bar["high"]) >= target:
                return i, target, "target"
        else:
            if float(bar["high"]) >= stop:
                return i, stop, "stop"
            if float(bar["low"]) <= target:
                return i, target, "target"

    final_idx = min(entry_idx + len(bars) - 1, len(bars) - 1)
    final_close = float(bars.iloc[final_idx]["close"])
    return final_idx, final_close, "timeout"


def run_backtest(
    price_df: pd.DataFrame,
    signals_df: pd.DataFrame,
    config: BacktestConfig = BacktestConfig(),
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Run a deterministic bar-by-bar backtest from signal events."""
    if signals_df.empty:
        summary = {
            "initial_balance": config.initial_balance,
            "ending_balance": config.initial_balance,
            "net_pnl": 0.0,
            "trade_count": 0,
            "win_rate": 0.0,
            "profit_factor": 0.0,
            "max_drawdown": 0.0,
        }
        return pd.DataFrame(), pd.DataFrame(), summary

    prices = price_df.reset_index(drop=True).copy()
    prices["timestamp"] = pd.to_datetime(prices["timestamp"])
    sigs = signals_df.copy()
    sigs["timestamp"] = pd.to_datetime(sigs["timestamp"])

    trades: list[Trade] = []
    equity_rows: list[dict[str, Any]] = []
    balance = config.initial_balance
    peak = balance
    max_drawdown = 0.0

    signal_lookup = {
        pd.Timestamp(row.timestamp): row
        for row in sigs.itertuples(index=False)
    }

    for i, bar in enumerate(prices.itertuples(index=False)):
        ts = pd.Timestamp(bar.timestamp)
        if ts not in signal_lookup:
            equity_rows.append({"timestamp": ts.isoformat(), "balance": balance})
            continue

        sig = signal_lookup[ts]
        direction = str(sig.direction)
        entry = float(sig.entry_price)
        if direction == "long":
            entry += config.slippage_points
        else:
            entry -= config.slippage_points

        stop = float(sig.stop_price)
        target = float(sig.target_price)

        lookahead = prices.iloc[i + 1 : i + 1 + config.max_holding_bars]
        if lookahead.empty:
            equity_rows.append({"timestamp": ts.isoformat(), "balance": balance})
            continue

        exit_idx, exit_price, outcome = _exit_trade(direction, i, stop, target, prices)

        if direction == "long":
            pnl_points = exit_price - entry
        else:
            pnl_points = entry - exit_price

        pnl_cash = pnl_points - config.commission_per_trade
        balance += pnl_cash
        peak = max(peak, balance)
        drawdown = peak - balance
        max_drawdown = max(max_drawdown, drawdown)

        trade = Trade(
            entry_time=ts.isoformat(),
            exit_time=pd.Timestamp(prices.iloc[exit_idx]["timestamp"]).isoformat(),
            direction=direction,
            entry_price=entry,
            exit_price=exit_price,
            stop_price=stop,
            target_price=target,
            pnl_points=float(pnl_points),
            pnl_cash=float(pnl_cash),
            outcome=outcome,
        )
        trades.append(trade)
        equity_rows.append({"timestamp": trade.exit_time, "balance": balance})

    trades_df = pd.DataFrame([asdict(t) for t in trades])
    equity_df = pd.DataFrame(equity_rows)

    wins = float((trades_df["pnl_cash"] > 0).sum()) if not trades_df.empty else 0.0
    losses = float((trades_df["pnl_cash"] < 0).sum()) if not trades_df.empty else 0.0
    gross_profit = float(trades_df.loc[trades_df["pnl_cash"] > 0, "pnl_cash"].sum()) if not trades_df.empty else 0.0
    gross_loss = abs(float(trades_df.loc[trades_df["pnl_cash"] < 0, "pnl_cash"].sum())) if not trades_df.empty else 0.0

    summary = {
        "initial_balance": config.initial_balance,
        "ending_balance": float(balance),
        "net_pnl": float(balance - config.initial_balance),
        "trade_count": int(len(trades_df)),
        "win_rate": float((wins / len(trades_df)) if len(trades_df) else 0.0),
        "profit_factor": float((gross_profit / gross_loss) if gross_loss > 0 else 0.0),
        "max_drawdown": float(max_drawdown),
        "wins": int(wins),
        "losses": int(losses),
    }

    return trades_df, equity_df, summary


def write_backtest_artifacts(
    output_dir: str,
    trades_df: pd.DataFrame,
    equity_df: pd.DataFrame,
    summary: dict[str, Any],
) -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    trades_df.to_csv(out / "trade_log.csv", index=False)
    equity_df.to_csv(out / "equity_curve.csv", index=False)
    pd.Series(summary).to_json(out / "backtest_summary.json", indent=2)
