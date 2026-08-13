from __future__ import annotations

import subprocess
import sys

from src.models import QueryFilters
from src.queries import query_prenoms
from src.registry import DatasetRegistry


def test_demo_four_countries_and_single_dataset_start():
    registry = DatasetRegistry()
    previous = registry.load()
    try:
        subprocess.run([sys.executable, "scripts/make_demo_data.py"], check=True)
        rows = [row for row in DatasetRegistry().load() if row["dataset_id"].endswith("_demo")]
        assert {row["country_code"] for row in rows} == {"FR", "BE", "CH", "IT"}
        df = query_prenoms(QueryFilters(dataset_ids=[row["dataset_id"] for row in rows], country_codes=["FR", "BE", "CH", "IT"], limit=100000))
        assert df["country_code"].n_unique() == 4
        assert df.filter(df["suppressed"]).height > 0
        assert df.filter(df["count"].is_null()).height > 0
    finally:
        registry.save(previous)
