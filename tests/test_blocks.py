import polars as pl

from src.blocks import aggregate_block


def test_block_weighted_mean_excludes_missing():
    df = pl.DataFrame(
        {
            "country_code": ["FR", "BE"],
            "year": [2000, 2000],
            "sex": ["F", "F"],
            "count": [10, 20],
            "frequency_per_10000": [100.0, 200.0],
        }
    )
    weighted = aggregate_block(df, "francophone", "weighted_frequency")
    mean = aggregate_block(df, "francophone", "country_mean")
    assert "CH" in weighted["excluded"]
    assert weighted["coverage"] < 100
    assert mean["value"] == 150

