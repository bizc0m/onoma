#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.loaders import read_dataset
from src.mapping import save_mapping
from src.models import DatasetMeta
from src.normalizer import normalize_dataset
from src.registry import DatasetRegistry
from src.store import write_dataset
from src.validator import validate_normalized

DATASET_ID = "fr_insee_national_1900_2025"
SOURCE_URL = "https://www.insee.fr/fr/statistiques/8595130?sommaire=8595113"
DOWNLOAD_URL = "https://www.insee.fr/fr/statistiques/fichier/8595130/prenoms-2025-nat_csv.zip"


def main() -> int:
    raw_dir = ROOT / "data" / "raw" / "FR" / DATASET_ID
    zip_path = raw_dir / "prenoms-2025-nat_csv.zip"
    csv_path = raw_dir / "prenoms-2025-nat.csv"
    if not zip_path.exists():
        raise SystemExit(f"Fichier absent: {zip_path}. Telechargez depuis {DOWNLOAD_URL}")
    if not csv_path.exists():
        with zipfile.ZipFile(zip_path) as archive:
            archive.extractall(raw_dir)

    df, detection = read_dataset(csv_path)
    mapping = {
        "columns": {"year": "periode", "first_name": "prenom", "sex": "sexe", "count": "valeur", "rank": "rang"},
        "sex_values": {"1": "M", "2": "F"},
        "geographic_level": "national",
        "country_code": "FR",
    }
    meta = DatasetMeta(
        dataset_id=DATASET_ID,
        dataset_name="Fichier des prenoms - national 1900-2025",
        country_code="FR",
        country_name="France",
        institution="INSEE",
        source_url=SOURCE_URL,
        download_url=DOWNLOAD_URL,
        local_path=str(csv_path),
        file_format=detection.file_format,
        delimiter=detection.delimiter,
        encoding=detection.encoding,
        period_start=1900,
        period_end=2025,
        geographic_level="national",
        language="fr",
        rounding_rule="multiple_of_5",
        notes=(
            "Source officielle INSEE. Effectifs arrondis au multiple de 5. "
            "Donnees avant 2012: France hors Mayotte. Les prenoms non diffuses ne doivent pas etre lus comme zero."
        ),
    )
    normalized = normalize_dataset(df, meta, mapping)
    report = validate_normalized(normalized, meta.period_start, meta.period_end)
    if not report.ok:
        print(json.dumps({"blocking": report.blocking}, ensure_ascii=False, indent=2))
        return 1
    write_dataset(DATASET_ID, normalized)
    meta.row_count = normalized.height
    meta.status = "active"
    meta.validation_summary = report.summary()
    registry = DatasetRegistry()
    rows = registry.load()
    for row in rows:
        if row.get("dataset_id", "").endswith("_demo"):
            row["status"] = "archived"
    registry.save(rows)
    registry.upsert(meta)
    save_mapping(DATASET_ID, mapping)
    (ROOT / "data" / "metadata" / f"{DATASET_ID}_source.json").write_text(
        json.dumps(
            {
                "dataset_id": DATASET_ID,
                "source_url": SOURCE_URL,
                "download_url": DOWNLOAD_URL,
                "source_page_checked": "2026-08-11",
                "source_notes": meta.notes,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Import reel OK: {DATASET_ID} - {normalized.height} lignes")
    print(f"Source: {SOURCE_URL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

