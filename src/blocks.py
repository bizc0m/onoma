from __future__ import annotations

import polars as pl

from .config import load_yaml


def get_block(block_id: str) -> dict:
    blocks = load_yaml("country_blocks.yml", {}).get("blocks", [])
    return next((block for block in blocks if block.get("block_id") == block_id), {})


def aggregate_block(df: pl.DataFrame, block_id: str, method: str = "weighted_frequency") -> dict:
    block = get_block(block_id)
    countries = block.get("countries", [])
    subset = df.filter(pl.col("country_code").is_in(countries) & pl.col("count").is_not_null())
    available = sorted(set(subset["country_code"].to_list())) if not subset.is_empty() else []
    excluded = [code for code in countries if code not in available]
    if subset.is_empty():
        return {"block_id": block_id, "value": None, "coverage": 0, "excluded": excluded, "method": method}
    if method == "country_mean":
        value = subset.group_by("country_code").agg(pl.col("frequency_per_10000").mean().alias("freq"))["freq"].mean()
    else:
        totals = subset.group_by(["country_code", "year", "sex"]).agg(pl.col("count").sum().alias("total"))
        joined = subset.join(totals, on=["country_code", "year", "sex"])
        numerator = joined["count"].sum()
        denominator = joined["total"].sum()
        value = None if not denominator else numerator / denominator * 10000
    return {"block_id": block_id, "value": value, "coverage": len(available) / max(len(countries), 1) * 100, "excluded": excluded, "method": method}

