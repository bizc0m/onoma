#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.mapping import save_mapping
from src.models import DatasetMeta
from src.normalizer import normalize_name
from src.registry import DatasetRegistry
from src.store import write_dataset
from src.validator import validate_normalized

DATASET_ID = "fr_insee_complete_1900_2025"
SOURCE_URL = "https://www.insee.fr/fr/statistiques/8595130?sommaire=8595113"
DOWNLOAD_URL = "https://www.insee.fr/fr/statistiques/fichier/8595130/prenoms-2025.parquet"


def main() -> int:
    raw_path = ROOT / "data" / "raw" / "FR" / DATASET_ID / "prenoms-2025.parquet"
    if not raw_path.exists():
        raise SystemExit(f"Fichier absent: {raw_path}. Telechargez depuis {DOWNLOAD_URL}")

    source = pl.read_parquet(raw_path)
    df = source.with_columns(
        pl.lit("FR").alias("country_code"),
        pl.lit("France").alias("country_name"),
        pl.col("periode").cast(pl.Int32).alias("year"),
        pl.col("prenom").alias("first_name"),
        pl.col("prenom").alias("first_name_original"),
        pl.col("prenom").map_elements(normalize_name, return_dtype=pl.Utf8).alias("first_name_normalized"),
        pl.when(pl.col("sexe") == "1").then(pl.lit("M")).when(pl.col("sexe") == "2").then(pl.lit("F")).otherwise(pl.lit("U")).alias("sex"),
        pl.col("valeur").cast(pl.Int64).alias("count"),
        pl.col("rang").cast(pl.Int32).alias("rank"),
        pl.when(pl.col("niveau_geographique") == "FRANCE")
        .then(pl.lit("national"))
        .when(pl.col("niveau_geographique") == "REG")
        .then(pl.lit("region"))
        .when(pl.col("niveau_geographique") == "DEP")
        .then(pl.lit("departement"))
        .otherwise(pl.lit("autre"))
        .alias("geographic_level"),
        pl.when(pl.col("niveau_geographique") == "FRANCE").then(None).otherwise(pl.col("geographie")).alias("geographic_code"),
        pl.lit(None).cast(pl.Utf8).alias("geographic_name"),
        pl.lit(None).cast(pl.Utf8).alias("region_code"),
        pl.lit(None).cast(pl.Utf8).alias("region_name"),
        pl.lit(DATASET_ID).alias("source_id"),
        pl.lit("Fichier des prenoms INSEE - complet 1900-2025").alias("source_name"),
        pl.lit(SOURCE_URL).alias("source_url"),
        pl.lit(1900).cast(pl.Int32).alias("data_period_start"),
        pl.lit(2025).cast(pl.Int32).alias("data_period_end"),
        pl.lit(None).cast(pl.Int32).alias("privacy_threshold"),
        pl.lit(False).alias("suppressed"),
        pl.lit(None).cast(pl.Utf8).alias("suppression_reason"),
        pl.lit("multiple_of_5").alias("rounding_rule"),
        pl.lit("partial").alias("comparability_status"),
        pl.lit("Source officielle INSEE. Effectifs arrondis au multiple de 5; absences non assimilables a zero.").alias("notes"),
    ).select(
        [
            "country_code",
            "country_name",
            "year",
            "first_name",
            "first_name_original",
            "first_name_normalized",
            "sex",
            "count",
            "rank",
            "geographic_level",
            "geographic_code",
            "geographic_name",
            "region_code",
            "region_name",
            "source_id",
            "source_name",
            "source_url",
            "data_period_start",
            "data_period_end",
            "privacy_threshold",
            "suppressed",
            "suppression_reason",
            "rounding_rule",
            "comparability_status",
            "notes",
        ]
    )
    totals = df.group_by(["source_id", "country_code", "year", "sex", "geographic_level", "geographic_code"]).agg(pl.col("count").sum().alias("_total"))
    df = (
        df.join(totals, on=["source_id", "country_code", "year", "sex", "geographic_level", "geographic_code"], how="left", nulls_equal=True)
        .with_columns(
            (pl.col("count") / pl.col("_total") * 100).alias("percentage"),
            (pl.col("count") / pl.col("_total") * 10000).alias("frequency_per_10000"),
        )
        .drop("_total")
    )
    df = df.select(
        [
            "country_code",
            "country_name",
            "year",
            "first_name",
            "first_name_original",
            "first_name_normalized",
            "sex",
            "count",
            "rank",
            "percentage",
            "frequency_per_10000",
            "geographic_level",
            "geographic_code",
            "geographic_name",
            "region_code",
            "region_name",
            "source_id",
            "source_name",
            "source_url",
            "data_period_start",
            "data_period_end",
            "privacy_threshold",
            "suppressed",
            "suppression_reason",
            "rounding_rule",
            "comparability_status",
            "notes",
        ]
    )

    meta = DatasetMeta(
        dataset_id=DATASET_ID,
        dataset_name="Fichier des prenoms INSEE - complet 1900-2025",
        country_code="FR",
        country_name="France",
        institution="INSEE",
        source_url=SOURCE_URL,
        download_url=DOWNLOAD_URL,
        local_path=str(raw_path),
        file_format="parquet",
        period_start=1900,
        period_end=2025,
        geographic_level="national/region/departement",
        language="fr",
        rounding_rule="multiple_of_5",
        row_count=df.height,
        status="active",
        notes="National, regional et departemental. Geographie du dernier millesime selon documentation INSEE.",
    )
    report = validate_normalized(df, meta.period_start, meta.period_end)
    if not report.ok:
        print(json.dumps({"blocking": report.blocking}, ensure_ascii=False, indent=2))
        return 1
    write_dataset(DATASET_ID, df)
    meta.validation_summary = report.summary()
    registry = DatasetRegistry()
    rows = registry.load()
    for row in rows:
        row["status"] = "archived"
    registry.save(rows)
    registry.upsert(meta)
    save_mapping(
        DATASET_ID,
        {
            "columns": {
                "year": "periode",
                "first_name": "prenom",
                "sex": "sexe",
                "count": "valeur",
                "rank": "rang",
                "geographic_level": "niveau_geographique",
                "geographic_code": "geographie",
            },
            "sex_values": {"1": "M", "2": "F"},
            "country_code": "FR",
        },
    )
    print(f"Import reel complet OK: {DATASET_ID} - {df.height} lignes")
    print(f"Source: {SOURCE_URL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
