from __future__ import annotations

import polars as pl

from src.models import DatasetMeta, QueryFilters
from src.normalizer import normalize_dataset
from src.registry import DatasetRegistry
from src.queries import query_prenoms
from src.store import write_dataset


def test_query_injection_value_is_literal(tmp_path, monkeypatch):
    registry = DatasetRegistry()
    previous = registry.load()
    registry.save([])
    try:
        raw = pl.DataFrame({"year": [2000], "name": ["Emma'; DROP TABLE prenoms; --"], "sex": ["F"], "count": [1]})
        meta = DatasetMeta("inj", "Injection", "FR", "France")
        out = normalize_dataset(raw, meta, {"columns": {"year": "year", "first_name": "name", "sex": "sex", "count": "count"}})
        write_dataset("inj", out)
        meta.status = "active"
        registry.upsert(meta)
        result = query_prenoms(QueryFilters(names=["emma'; drop table prenoms; --"]))
        assert result.height == 1
    finally:
        registry.save(previous)
