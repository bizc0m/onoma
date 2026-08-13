from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any

from .config import load_yaml, save_yaml

TARGETS = {
    "year": ["year", "annee", "année", "anno", "jaar", "an"],
    "first_name": ["first_name", "prenom", "prénom", "preusuel", "nome", "voornaam", "name"],
    "sex": ["sex", "sexe", "sesso", "geslacht", "gender"],
    "count": ["count", "nombre", "numero", "aantal", "n", "effectif"],
    "rank": ["rank", "rang", "rango"],
    "geographic_code": ["geographic_code", "dpt", "departement", "canton", "province", "code"],
    "geographic_name": ["geographic_name", "territoire", "region", "gemeente", "nom_geo"],
}


def slugify(value: str) -> str:
    cleaned = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", cleaned.strip().lower()).strip("_")
    return cleaned


def auto_mapping(columns: list[str], threshold: float = 0.72) -> dict[str, str | None]:
    normalized = {column: slugify(column) for column in columns}
    result: dict[str, str | None] = {}
    for target, aliases in TARGETS.items():
        best_column, best_score = None, 0.0
        for column, clean in normalized.items():
            score = max(SequenceMatcher(None, clean, slugify(alias)).ratio() for alias in aliases)
            if clean in [slugify(alias) for alias in aliases]:
                score = 1.0
            if score > best_score:
                best_column, best_score = column, score
        result[target] = best_column if best_score >= threshold else None
    return result


def load_mappings() -> dict[str, Any]:
    return load_yaml("dataset_mappings.yml", {})


def save_mapping(dataset_id: str, mapping: dict[str, Any]) -> None:
    data = load_mappings()
    data[dataset_id] = mapping
    save_yaml("dataset_mappings.yml", data)

