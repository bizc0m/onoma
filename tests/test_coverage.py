import polars as pl

from src.coverage import common_period


def test_common_period_depths_and_coverage():
    df = pl.DataFrame({"country_code": ["FR", "FR", "IT", "IT"], "year": [1900, 2020, 1999, 2025]})
    result = common_period(df, ["FR", "IT", "CH"])
    assert result["period_start"] == 1999
    assert result["period_end"] == 2020
    assert "CH" in result["excluded"]
    assert result["status"] == "partial"

