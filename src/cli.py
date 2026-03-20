"""Command line interface for ingestion, signals, backtest, and paper execution."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .ingestion import ingest_csv, report_to_dict
from .pipeline import run_full_pipeline, run_paper_from_signals, run_signals


def _cmd_ingest(args: argparse.Namespace) -> int:
    _, report = ingest_csv(
        input_path=args.input,
        output_dir=args.output,
        input_timezone=args.input_timezone,
        output_timezone=args.output_timezone,
        symbol=args.symbol,
    )
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / "validation_report.json"
    report_path.write_text(json.dumps(report_to_dict(report), indent=2))
    print(f"Wrote {report_path}")
    return 0


def _cmd_run_signals(args: argparse.Namespace) -> int:
    df = pd.read_csv(args.input, parse_dates=["timestamp"])
    signals = run_signals(df)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    signals.to_csv(out_path, index=False)
    print(f"Wrote {out_path} ({len(signals)} signals)")
    return 0


def _cmd_run_backtest(args: argparse.Namespace) -> int:
    result = run_full_pipeline(
        input_path=args.input,
        output_root=args.output,
        symbol=args.symbol,
        input_timezone=args.input_timezone,
        output_timezone=args.output_timezone,
    )
    print(json.dumps(result, indent=2))
    return 0


def _cmd_run_paper(args: argparse.Namespace) -> int:
    signals = pd.read_csv(args.signals, parse_dates=["timestamp"])
    orders = run_paper_from_signals(
        signals=signals,
        output_dir=args.output,
        symbol=args.symbol,
        quantity=args.quantity,
    )
    print(f"Wrote {Path(args.output) / 'paper_orders.csv'} ({len(orders)} events)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="goldbach")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest-data", help="Validate and canonicalize CSV input")
    ingest.add_argument("--input", required=True)
    ingest.add_argument("--output", required=True)
    ingest.add_argument("--symbol", default="NQ")
    ingest.add_argument("--input-timezone", default="America/New_York")
    ingest.add_argument("--output-timezone", default="UTC")
    ingest.set_defaults(func=_cmd_ingest)

    run_signals_cmd = sub.add_parser("run-signals", help="Generate signals from canonical CSV")
    run_signals_cmd.add_argument("--input", required=True)
    run_signals_cmd.add_argument("--output", required=True)
    run_signals_cmd.set_defaults(func=_cmd_run_signals)

    backtest = sub.add_parser("run-backtest", help="Run full pipeline and output run artifacts")
    backtest.add_argument("--input", required=True)
    backtest.add_argument("--output", required=True)
    backtest.add_argument("--symbol", default="NQ")
    backtest.add_argument("--input-timezone", default="America/New_York")
    backtest.add_argument("--output-timezone", default="UTC")
    backtest.set_defaults(func=_cmd_run_backtest)

    paper = sub.add_parser("run-paper", help="Route generated signals through paper adapter")
    paper.add_argument("--signals", required=True)
    paper.add_argument("--output", required=True)
    paper.add_argument("--symbol", default="NQ")
    paper.add_argument("--quantity", type=int, default=1)
    paper.set_defaults(func=_cmd_run_paper)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
