from __future__ import annotations

import re
import unicodedata
from typing import Any

import polars as pl

from .config import load_yaml
from .models import DatasetMeta
from .schema import align_normalized_schema

SUPPRESSED_MARKERS = {"", "NA", "N/A", "nd", "ND", ".", "-", "secret", "*", "<5", "≤5", "<=5"}


def normalize_name(value: Any) -> str:
    text = "" if value is None else str(value)
    text = text.strip().replace("’", "'").replace("`", "'")
    text = re.sub(r"[\s\-]+", " ", text)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text.lower()).strip()


def normalize_sex(value: Any, sex_values: dict[str, str] | None = None) -> str:
    if value is None:
        return "U"
    raw = str(value).strip()
    if sex_values and raw in sex_values:
        return sex_values[raw]
    mappings = load_yaml("sex_mappings.yml", {})
    lowered = raw.lower()
    for canonical, values in mappings.get("values", {}).items():
        if raw in values or lowered in [str(v).lower() for v in values]:
            return canonical
    return {"1": "M", "2": "F", "m": "M", "f": "F", "v": "F"}.get(lowered, "U")


def parse_count(value: Any) -> tuple[int | None, bool, str | None]:
    if value is None:
        return None, False, None
    raw = str(value).strip()
    if raw in SUPPRESSED_MARKERS:
        reason = "less_than_5" if raw in {"<5", "≤5", "<=5"} else "not_published"
        return None, True, reason
    try:
        cleaned = raw.replace("\u202f", "").replace(" ", "").replace(",", ".")
        return int(float(cleaned)), False, None
    except ValueError:
        return None, True, "not_published"


def normalize_dataset(df: pl.DataFrame, meta: DatasetMeta, mapping: dict[str, Any]) -> pl.DataFrame:
    columns = mapping.get("columns", mapping)
    sex_values = mapping.get("sex_values", {})
    records: list[dict[str, Any]] = []
    for row in df.to_dicts():
        first_original = str(row.get(columns.get("first_name"), "")).strip()
        count, suppressed, reason = parse_count(row.get(columns.get("count")))
        year_raw = row.get(columns.get("year"))
        try:
            year = int(year_raw)
        except (TypeError, ValueError):
            year = None
        if year is None or not first_original:
            continue
        records.append(
            {
                "country_code": meta.country_code,
                "country_name": meta.country_name,
                "year": year,
                "first_name": first_original,
                "first_name_original": first_original,
                "first_name_normalized": normalize_name(first_original),
                "sex": normalize_sex(row.get(columns.get("sex")), sex_values),
                "count": count,
                "rank": row.get(columns.get("rank")) if columns.get("rank") else None,
                "percentage": None,
                "frequency_per_10000": None,
                "geographic_level": mapping.get("geographic_level") or meta.geographic_level,
                "geographic_code": row.get(columns.get("geographic_code")) if columns.get("geographic_code") else None,
                "geographic_name": row.get(columns.get("geographic_name")) if columns.get("geographic_name") else None,
                "region_code": row.get(columns.get("region_code")) if columns.get("region_code") else None,
                "region_name": row.get(columns.get("region_name")) if columns.get("region_name") else None,
                "source_id": meta.dataset_id,
                "source_name": meta.dataset_name,
                "source_url": meta.source_url,
                "data_period_start": meta.period_start or year,
                "data_period_end": meta.period_end,
                "privacy_threshold": meta.privacy_threshold,
                "suppressed": suppressed,
                "suppression_reason": reason,
                "rounding_rule": meta.rounding_rule,
                "comparability_status": "comparable",
                "notes": meta.notes,
            }
        )
    out = align_normalized_schema(pl.DataFrame(records))
    out = compute_rank(out)
    return compute_relative_metrics(out)


def compute_rank(df: pl.DataFrame) -> pl.DataFrame:
    if df.is_empty():
        return df
    needs_rank = df["rank"].null_count() > 0
    if not needs_rank:
        return df
    return df.with_columns(
        pl.when(pl.col("count").is_not_null())
        .then(pl.col("count").rank(method="min", descending=True).over(["source_id", "year", "sex", "geographic_level", "geographic_code"]))
        .otherwise(None)
        .cast(pl.Int32)
        .alias("rank")
    )


def compute_relative_metrics(df: pl.DataFrame) -> pl.DataFrame:
    if df.is_empty():
        return df
    totals = df.group_by(["source_id", "country_code", "year", "sex", "geographic_level", "geographic_code"]).agg(
        pl.col("count").sum().alias("_total_births")
    )
    return (
        df.join(totals, on=["source_id", "country_code", "year", "sex", "geographic_level", "geographic_code"], how="left", nulls_equal=True)
        .with_columns(
            pl.when((pl.col("count").is_not_null()) & (pl.col("_total_births") > 0))
            .then(pl.col("count") / pl.col("_total_births") * 100)
            .otherwise(None)
            .alias("percentage"),
            pl.when((pl.col("count").is_not_null()) & (pl.col("_total_births") > 0))
            .then(pl.col("count") / pl.col("_total_births") * 10000)
            .otherwise(None)
            .alias("frequency_per_10000"),
        )
        .drop("_total_births")
    )
