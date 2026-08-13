import polars as pl

from src.models import DatasetMeta
from src.normalizer import normalize_dataset
from src.validator import validate_normalized


def test_validator_distinguishes_masked_and_missing():
    df = pl.DataFrame({"year": [2000, 2001], "name": ["Emma", "Lina"], "sex": ["F", "F"], "count": ["<5", None]})
    out = normalize_dataset(df, DatasetMeta("d", "D", "FR", "France"), {"columns": {"year": "year", "first_name": "name", "sex": "sex", "count": "count"}})
    report = validate_normalized(out)
    assert report.ok
    assert any("masquees" in warning for warning in report.warnings)

