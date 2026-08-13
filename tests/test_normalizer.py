from __future__ import annotations

import polars as pl

from src.models import DatasetMeta
from src.normalizer import normalize_dataset, normalize_name, normalize_sex


def test_normalization_missing_suppressed_and_variants():
    df = pl.DataFrame(
        {
            "annee": [2000, 2000, 2001],
            "prenom": ["Sofia", "Sofía", "Jean  -  Luc"],
            "sexe": ["F", "F", "M"],
            "nombre": [10, "<5", None],
        },
        strict=False,
    )
    meta = DatasetMeta("x", "X", "CH", "Suisse", period_start=2000, period_end=2001)
    out = normalize_dataset(df, meta, {"columns": {"year": "annee", "first_name": "prenom", "sex": "sexe", "count": "nombre"}})
    assert out.filter(pl.col("first_name_original") == "Sofía")["suppressed"][0] is True
    assert out.filter(pl.col("first_name_original") == "Sofia")["count"][0] == 10
    assert normalize_name("Jean  -  Lúc") == "jean luc"
    assert normalize_sex("girls") == "F"
    assert set(out["first_name_original"]) >= {"Sofia", "Sofía"}
