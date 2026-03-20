from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.ingestion import IngestionError, ingest_csv


def test_ingest_csv_accepts_frd_shape(tmp_path: Path) -> None:
    src = tmp_path / "sample.csv"
    src.write_text(
        "timestamp,open,high,low,close,volume,open interest\n"
        "2026-02-15 18:00:00,10,12,9,11,100,200\n"
        "2026-02-15 18:01:00,11,13,10,12,110,201\n"
    )

    df, report = ingest_csv(str(src), str(tmp_path / "out"), symbol="NQ")

    assert list(df.columns) == [
        "timestamp",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "open_interest",
    ]
    assert report.row_count == 2
    assert Path(report.output_path).exists()


def test_ingest_csv_rejects_duplicate_timestamps(tmp_path: Path) -> None:
    src = tmp_path / "dup.csv"
    src.write_text(
        "timestamp,open,high,low,close\n"
        "2026-02-15 18:00:00,10,12,9,11\n"
        "2026-02-15 18:00:00,11,13,10,12\n"
    )

    with pytest.raises(IngestionError):
        ingest_csv(str(src), str(tmp_path / "out"), symbol="NQ")
