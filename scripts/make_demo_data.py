#!/usr/bin/env python3
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pandas as pd
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.loaders import read_dataset
from src.models import DatasetMeta
from src.normalizer import normalize_dataset
from src.registry import DatasetRegistry
from src.store import write_dataset

RAW = ROOT / "data" / "raw"

NAMES = ["Emma", "Lina", "Mia", "Sofia", "Sophia", "Sofía"]


def rows(years, names, sex_values, geo_values=None, start=10):
    out = []
    for year in years:
        for idx, name in enumerate(names):
            value = start + (year % 10) * 2 + idx * 3
            if name == "Sofía" and year == min(years):
                count = "<5"
            elif name == "Mia" and year == max(years):
                count = None
            else:
                count = value
            for geo in geo_values or [None]:
                out.append((year, name, sex_values[idx % len(sex_values)], count, geo))
    return out


def write_sources() -> list[tuple[str, Path, DatasetMeta, dict]]:
    RAW.mkdir(parents=True, exist_ok=True)
    for country, dataset_id in [("FR", "fr_demo"), ("BE", "be_demo"), ("CH", "ch_demo"), ("IT", "it_demo")]:
        demo_dir = RAW / country / dataset_id
        if demo_dir.exists():
            shutil.rmtree(demo_dir)
    datasets = []

    fr_dir = RAW / "FR" / "fr_demo"
    fr_dir.mkdir(parents=True)
    fr = pd.DataFrame(rows(range(2000, 2006), NAMES, ["2"], ["01", "38"]), columns=["annee", "preusuel", "sexe", "nombre", "dpt"])
    fr_path = fr_dir / "fr_demo.csv"
    fr.to_csv(fr_path, sep=";", index=False, encoding="utf-8-sig")
    datasets.append(("fr_demo", fr_path, DatasetMeta("fr_demo", "Demo France", "FR", "France", "INSEE demo", "demo://fr", period_start=2000, period_end=2005, geographic_level="departement"), {"columns": {"year": "annee", "first_name": "preusuel", "sex": "sexe", "count": "nombre", "geographic_code": "dpt"}, "sex_values": {"2": "F"}, "geographic_level": "departement"}))

    be_dir = RAW / "BE" / "be_demo"
    be_dir.mkdir(parents=True)
    be = pd.DataFrame(rows(range(2001, 2007), NAMES, ["V"], ["BRU", "VAN"]), columns=["jaar", "voornaam", "geslacht", "aantal", "province"])
    be_path = be_dir / "be_demo.tsv"
    be.to_csv(be_path, sep="\t", index=False, encoding="latin-1")
    datasets.append(("be_demo", be_path, DatasetMeta("be_demo", "Demo Belgique", "BE", "Belgique", "Statbel demo", "demo://be", period_start=2001, period_end=2006, geographic_level="province", privacy_threshold=5), {"columns": {"year": "jaar", "first_name": "voornaam", "sex": "geslacht", "count": "aantal", "geographic_code": "province"}, "sex_values": {"V": "F"}, "geographic_level": "province"}))

    ch_dir = RAW / "CH" / "ch_demo"
    ch_dir.mkdir(parents=True)
    ch_rows = [{"annee": y, "prenom": n, "sexe": "filles", "nombre": c, "canton": g} for y, n, s, c, g in rows(range(1998, 2004), NAMES, ["filles"], ["GE", "VD"], start=7)]
    ch_path = ch_dir / "ch_demo.json"
    pd.DataFrame(ch_rows).to_json(ch_path, orient="records", force_ascii=False)
    datasets.append(("ch_demo", ch_path, DatasetMeta("ch_demo", "Demo Suisse", "CH", "Suisse", "OFS demo", "demo://ch", period_start=1998, period_end=2003, geographic_level="canton"), {"columns": {"year": "annee", "first_name": "prenom", "sex": "sexe", "count": "nombre", "geographic_code": "canton"}, "sex_values": {"filles": "F"}, "geographic_level": "canton"}))

    it_dir = RAW / "IT" / "it_demo"
    it_dir.mkdir(parents=True)
    it = pd.DataFrame(rows(range(1999, 2008), NAMES, ["F"], None, start=9), columns=["anno", "nome", "sesso", "numero", "unused"])
    it_path = it_dir / "it_demo.xlsx"
    it.to_excel(it_path, index=False)
    datasets.append(("it_demo", it_path, DatasetMeta("it_demo", "Demo Italie", "IT", "Italie", "ISTAT demo", "demo://it", period_start=1999, period_end=2007, geographic_level="national"), {"columns": {"year": "anno", "first_name": "nome", "sex": "sesso", "count": "numero"}, "sex_values": {"F": "F"}, "geographic_level": "national"}))
    return datasets


def main() -> None:
    registry = DatasetRegistry()
    for dataset_id, path, meta, mapping in write_sources():
        df, detection = read_dataset(path)
        normalized = normalize_dataset(df, meta, mapping)
        write_dataset(dataset_id, normalized)
        meta.local_path = str(path)
        meta.file_format = detection.file_format
        meta.delimiter = detection.delimiter
        meta.encoding = detection.encoding
        meta.row_count = normalized.height
        meta.status = "active"
        meta.validation_summary = "DONNEES DE TEST - NON REELLES"
        registry.upsert(meta)
    print("DONNEES DE TEST - NON REELLES generees: FR, BE, CH, IT")


if __name__ == "__main__":
    main()
