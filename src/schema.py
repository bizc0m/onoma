from __future__ import annotations

import polars as pl

try:
    import pandera.polars as pa
except Exception:  # pragma: no cover
    pa = None

from .config import NORMALIZED_COLUMNS

POLARS_SCHEMA = {
    "country_code": pl.Utf8,
    "country_name": pl.Utf8,
    "year": pl.Int32,
    "first_name": pl.Utf8,
    "first_name_original": pl.Utf8,
    "first_name_normalized": pl.Utf8,
    "sex": pl.Utf8,
    "count": pl.Int64,
    "rank": pl.Int32,
    "percentage": pl.Float64,
    "frequency_per_10000": pl.Float64,
    "geographic_level": pl.Utf8,
    "geographic_code": pl.Utf8,
    "geographic_name": pl.Utf8,
    "region_code": pl.Utf8,
    "region_name": pl.Utf8,
    "source_id": pl.Utf8,
    "source_name": pl.Utf8,
    "source_url": pl.Utf8,
    "data_period_start": pl.Int32,
    "data_period_end": pl.Int32,
    "privacy_threshold": pl.Int32,
    "suppressed": pl.Boolean,
    "suppression_reason": pl.Utf8,
    "rounding_rule": pl.Utf8,
    "comparability_status": pl.Utf8,
    "notes": pl.Utf8,
}


def pandera_schema():
    if pa is None:
        return None
    return pa.DataFrameSchema(
        {
            "country_code": pa.Column(str, nullable=False),
            "country_name": pa.Column(str, nullable=False),
            "year": pa.Column(int, nullable=False),
            "first_name": pa.Column(str, nullable=False),
            "first_name_original": pa.Column(str, nullable=False),
            "first_name_normalized": pa.Column(str, nullable=False),
            "sex": pa.Column(str, checks=pa.Check.isin(["F", "M", "U"]), nullable=False),
            "count": pa.Column(int, nullable=True),
            "rank": pa.Column(int, nullable=True),
            "percentage": pa.Column(float, nullable=True),
            "frequency_per_10000": pa.Column(float, nullable=True),
            "geographic_level": pa.Column(str, nullable=False),
            "geographic_code": pa.Column(str, nullable=True),
            "geographic_name": pa.Column(str, nullable=True),
            "region_code": pa.Column(str, nullable=True),
            "region_name": pa.Column(str, nullable=True),
            "source_id": pa.Column(str, nullable=False),
            "source_name": pa.Column(str, nullable=False),
            "source_url": pa.Column(str, nullable=True),
            "data_period_start": pa.Column(int, nullable=False),
            "data_period_end": pa.Column(int, nullable=True),
            "privacy_threshold": pa.Column(int, nullable=True),
            "suppressed": pa.Column(bool, nullable=False),
            "suppression_reason": pa.Column(str, nullable=True),
            "rounding_rule": pa.Column(str, nullable=True),
            "comparability_status": pa.Column(str, nullable=False),
            "notes": pa.Column(str, nullable=True),
        },
        coerce=True,
    )


def align_normalized_schema(df: pl.DataFrame) -> pl.DataFrame:
    for column, dtype in POLARS_SCHEMA.items():
        if column not in df.columns:
            df = df.with_columns(pl.lit(None).cast(dtype).alias(column))
    return df.select(NORMALIZED_COLUMNS).with_columns(
        [pl.col(column).cast(dtype, strict=False) for column, dtype in POLARS_SCHEMA.items()]
    )

