from __future__ import annotations

from pathlib import Path

import duckdb
import polars as pl

from .config import NORMALIZED_DIR
from .registry import DatasetRegistry


def parquet_path(dataset_id: str) -> Path:
    return NORMALIZED_DIR / f"{dataset_id}.parquet"


def write_dataset(dataset_id: str, df: pl.DataFrame) -> Path:
    path = parquet_path(dataset_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(path)
    return path


def active_parquet_files(registry: DatasetRegistry | None = None) -> list[str]:
    registry = registry or DatasetRegistry()
    files = []
    for row in registry.active():
        path = parquet_path(row["dataset_id"])
        if path.exists():
            files.append(str(path))
    return files


def connect(files: list[str] | None = None) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database=":memory:")
    files = files if files is not None else active_parquet_files()
    if files:
        con.read_parquet(files).create_view("prenoms")
    else:
        con.execute(
            """
            CREATE VIEW prenoms AS
            SELECT * FROM (VALUES
              (NULL::VARCHAR,NULL::VARCHAR,NULL::INTEGER,NULL::VARCHAR,NULL::VARCHAR,NULL::VARCHAR,NULL::VARCHAR,
               NULL::BIGINT,NULL::INTEGER,NULL::DOUBLE,NULL::DOUBLE,NULL::VARCHAR,NULL::VARCHAR,NULL::VARCHAR,
               NULL::VARCHAR,NULL::VARCHAR,NULL::VARCHAR,NULL::VARCHAR,NULL::VARCHAR,NULL::INTEGER,NULL::INTEGER,
               NULL::INTEGER,NULL::BOOLEAN,NULL::VARCHAR,NULL::VARCHAR,NULL::VARCHAR,NULL::VARCHAR)
            ) AS t(country_code,country_name,year,first_name,first_name_original,first_name_normalized,sex,count,rank,
              percentage,frequency_per_10000,geographic_level,geographic_code,geographic_name,region_code,region_name,
              source_id,source_name,source_url,data_period_start,data_period_end,privacy_threshold,suppressed,
              suppression_reason,rounding_rule,comparability_status,notes)
            WHERE 1=0
            """
        )
    return con
