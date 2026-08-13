from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
NORMALIZED_DIR = DATA_DIR / "normalized"
METADATA_DIR = DATA_DIR / "metadata"
SAVED_VIEWS_DIR = DATA_DIR / "saved_views"
GEOGRAPHY_DIR = DATA_DIR / "geography"
OUTPUTS_DIR = ROOT / "outputs"

NORMALIZED_COLUMNS = [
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

ALLOWED_SORT_COLUMNS = set(NORMALIZED_COLUMNS) | {"indexed_base_100", "decade"}


def ensure_dirs() -> None:
    for path in [RAW_DIR, NORMALIZED_DIR, METADATA_DIR, SAVED_VIEWS_DIR, GEOGRAPHY_DIR, OUTPUTS_DIR]:
        path.mkdir(parents=True, exist_ok=True)


def load_yaml(name: str, default: Any = None) -> Any:
    path = CONFIG_DIR / name
    if not path.exists():
        return {} if default is None else default
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or ({} if default is None else default)


def save_yaml(name: str, data: Any) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with (CONFIG_DIR / name).open("w", encoding="utf-8") as fh:
        yaml.safe_dump(data, fh, allow_unicode=True, sort_keys=True)


ensure_dirs()

