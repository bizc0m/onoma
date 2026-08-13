from __future__ import annotations

from pathlib import Path

from .config import GEOGRAPHY_DIR


def geojson_path(level: str) -> Path:
    names = {"departement": "departements.geojson", "region": "regions.geojson", "country": "countries.geojson", "national": "countries.geojson"}
    return GEOGRAPHY_DIR / names.get(level, f"{level}.geojson")


def geography_available(level: str) -> bool:
    return geojson_path(level).exists()


def unavailable_message(level: str) -> str:
    return f"Geographie indisponible - deposez le fichier GeoJSON {geojson_path(level).name} dans data/geography/"

