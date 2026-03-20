from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.pipeline import run_full_pipeline


def test_full_pipeline_writes_core_artifacts(tmp_path: Path) -> None:
    input_csv = tmp_path / "input.csv"
    rows = ["timestamp,open,high,low,close,volume"]
    start = pd.Timestamp("2026-02-15 18:00:00")
    for i in range(90):
        ts = start + pd.Timedelta(minutes=i)
        o = 20000 + i
        h = o + 10
        l = o - 10
        c = o + 1
        rows.append(f"{ts:%Y-%m-%d %H:%M:%S},{o},{h},{l},{c},100")
    input_csv.write_text("\n".join(rows) + "\n")

    result = run_full_pipeline(
        input_path=str(input_csv),
        output_root=str(tmp_path / "runs"),
        symbol="NQ",
    )

    run_dir = Path(result["run_dir"])
    assert (run_dir / "validation_report.json").exists()
    assert (run_dir / "signals.csv").exists()
    assert (run_dir / "backtest_summary.json").exists()
    assert (run_dir / "trade_log.csv").exists()
    assert (run_dir / "equity_curve.csv").exists()

    summary = json.loads((run_dir / "backtest_summary.json").read_text())
    assert "trade_count" in summary
    assert "ending_balance" in summary
