"""Data ingestion and validation for FRD-style futures CSV files."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

REQUIRED_COLUMNS = ["timestamp", "open", "high", "low", "close"]
OPTIONAL_COLUMNS = ["volume", "open_interest"]
ALIASES = {"open interest": "open_interest"}


@dataclass
class IngestionReport:
    input_path: str
    row_count: int
    output_path: str
    duplicate_timestamps: int
    monotonic_increasing: bool
    inferred_frequency: str
    timezone_input: str
    timezone_output: str
    columns: list[str]


class IngestionError(ValueError):
    """Raised when an input file fails validation."""


def _normalize_columns(cols: Iterable[str]) -> list[str]:
    normalized = []
    for col in cols:
        key = col.strip().lower()
        normalized.append(ALIASES.get(key, key))
    return normalized


def validate_input_frame(df: pd.DataFrame) -> None:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise IngestionError(f"Missing required columns: {missing}")

    if df["timestamp"].isna().any():
        raise IngestionError("timestamp contains null values")

    duplicate_count = int(df["timestamp"].duplicated().sum())
    if duplicate_count > 0:
        raise IngestionError(f"duplicate timestamps found: {duplicate_count}")

    if not bool(df["timestamp"].is_monotonic_increasing):
        raise IngestionError("timestamps must be strictly monotonic increasing")


def ingest_csv(
    input_path: str,
    output_dir: str,
    input_timezone: str = "America/New_York",
    output_timezone: str = "UTC",
    symbol: str = "NQ",
) -> tuple[pd.DataFrame, IngestionReport]:
    """Validate and canonicalize an FRD-style CSV file."""
    in_path = Path(input_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(in_path)
    df.columns = _normalize_columns(df.columns)

    if "timestamp" not in df.columns:
        raise IngestionError("CSV must include a timestamp column")

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.sort_values("timestamp").reset_index(drop=True)
    validate_input_frame(df)

    # Normalize timezones for deterministic downstream behavior.
    ts = df["timestamp"]
    if ts.dt.tz is None:
        ts = ts.dt.tz_localize(input_timezone)
    ts = ts.dt.tz_convert(output_timezone)
    df["timestamp"] = ts

    keep_cols = REQUIRED_COLUMNS + [c for c in OPTIONAL_COLUMNS if c in df.columns]
    df = df[keep_cols]

    if len(df) >= 3:
        freq = pd.infer_freq(df["timestamp"]) or "unknown"
    else:
        freq = "unknown"

    output_path = out_dir / f"{symbol}_canonical.csv"
    df.to_csv(output_path, index=False)

    report = IngestionReport(
        input_path=str(in_path),
        row_count=len(df),
        output_path=str(output_path),
        duplicate_timestamps=0,
        monotonic_increasing=True,
        inferred_frequency=str(freq),
        timezone_input=input_timezone,
        timezone_output=output_timezone,
        columns=list(df.columns),
    )
    return df, report


def report_to_dict(report: IngestionReport) -> dict:
    return asdict(report)
