#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import METADATA_DIR
from src.registry import DatasetRegistry
from src.store import parquet_path
from src.validator import validate_normalized


def main() -> int:
    registry = DatasetRegistry()
    reports = {}
    exit_code = 0
    for row in registry.load():
        path = parquet_path(row["dataset_id"])
        if not path.exists():
            reports[row["dataset_id"]] = {"blocking": ["Parquet normalise absent"], "warnings": []}
            exit_code = 1
            continue
        df = pl.read_parquet(path)
        report = validate_normalized(df, row.get("period_start"), row.get("period_end"))
        reports[row["dataset_id"]] = {
            "summary": report.summary(),
            "blocking": report.blocking,
            "warnings": report.warnings,
            "completeness": report.completeness,
        }
        if not report.ok:
            exit_code = 1
    out = METADATA_DIR / "quality_reports.json"
    out.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
