"""End-to-end pipeline helpers for ingestion, signal generation, and backtests."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandas as pd

from .backtest import BacktestConfig, run_backtest
from .data_feed import align_27min_bars
from .execution import OrderRequest, PaperExecutionAdapter, RiskConfig
from .ingestion import ingest_csv, report_to_dict
from .signals import SignalConfig, SignalScanner


def _to_signal_rows(signals: list[Any]) -> pd.DataFrame:
    rows = []
    for sig in signals:
        rows.append(
            {
                "timestamp": pd.Timestamp(sig.timestamp),
                "direction": sig.direction.value,
                "strength": sig.strength.name,
                "entry_price": sig.entry_price,
                "stop_price": sig.stop_price,
                "target_price": sig.target_price,
                "notes": sig.notes,
            }
        )
    return pd.DataFrame(rows)


def run_signals(df: pd.DataFrame, signal_config: SignalConfig | None = None) -> pd.DataFrame:
    signal_config = signal_config or SignalConfig()
    htf = align_27min_bars(df)

    scanner = SignalScanner(config=signal_config)
    for row in htf.itertuples(index=False):
        scanner.scan(
            current_price=float(row.close),
            htf_data=htf[htf["timestamp"] <= row.timestamp],
            timestamp=pd.Timestamp(row.timestamp).to_pydatetime(),
        )

    return _to_signal_rows(scanner.signals)


def run_full_pipeline(
    input_path: str,
    output_root: str,
    symbol: str = "NQ",
    input_timezone: str = "America/New_York",
    output_timezone: str = "UTC",
) -> dict[str, Any]:
    """Run ingest -> signals -> backtest and write artifacts to a run folder."""
    run_id = pd.Timestamp.now(tz="UTC").strftime("%Y%m%dT%H%M%SZ")
    run_dir = Path(output_root) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    df, report = ingest_csv(
        input_path=input_path,
        output_dir=str(run_dir),
        input_timezone=input_timezone,
        output_timezone=output_timezone,
        symbol=symbol,
    )

    signals = run_signals(df)
    signals_out = run_dir / "signals.csv"
    signals.to_csv(signals_out, index=False)

    trades, equity, summary = run_backtest(df, signals, BacktestConfig())
    trades.to_csv(run_dir / "trade_log.csv", index=False)
    equity.to_csv(run_dir / "equity_curve.csv", index=False)
    pd.Series(summary).to_json(run_dir / "backtest_summary.json", indent=2)

    validation_report = report_to_dict(report)
    validation_report["signals_count"] = int(len(signals))
    validation_report["trade_count"] = int(len(trades))
    pd.Series(validation_report).to_json(run_dir / "validation_report.json", indent=2)

    return {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "validation_report": validation_report,
        "summary": summary,
    }


def run_paper_from_signals(
    signals: pd.DataFrame,
    output_dir: str,
    symbol: str = "NQ",
    quantity: int = 1,
    risk: RiskConfig = RiskConfig(),
) -> pd.DataFrame:
    adapter = PaperExecutionAdapter(risk=risk)

    for sig in signals.itertuples(index=False):
        side = "buy" if sig.direction == "long" else "sell"
        order = OrderRequest(
            timestamp=str(pd.Timestamp(sig.timestamp).isoformat()),
            symbol=symbol,
            side=side,
            quantity=quantity,
            price=float(sig.entry_price),
            stop_price=float(sig.stop_price),
            target_price=float(sig.target_price),
        )
        adapter.submit_order(order)

    orders = adapter.to_frame()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    orders.to_csv(out / "paper_orders.csv", index=False)
    return orders
