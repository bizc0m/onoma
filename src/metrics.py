from __future__ import annotations

import polars as pl


def peaks(df: pl.DataFrame, value_col: str = "count") -> dict:
    available = df.filter(pl.col(value_col).is_not_null())
    if available.is_empty():
        return {"years": [], "value": None}
    value = available[value_col].max()
    years = available.filter(pl.col(value_col) == value)["year"].to_list()
    return {"years": years, "value": value}


def all_peaks(df: pl.DataFrame) -> dict:
    return {
        "peak_count": peaks(df, "count"),
        "peak_frequency": peaks(df, "frequency_per_10000"),
        "best_rank": _best_rank(df),
    }


def _best_rank(df: pl.DataFrame) -> dict:
    available = df.filter(pl.col("rank").is_not_null())
    if available.is_empty():
        return {"years": [], "value": None}
    value = available["rank"].min()
    return {"years": available.filter(pl.col("rank") == value)["year"].to_list(), "value": value}


def progression(df: pl.DataFrame, period_a: tuple[int, int], period_b: tuple[int, int], value_col: str = "count") -> dict:
    a = df.filter(pl.col("year").is_between(*period_a) & pl.col(value_col).is_not_null())
    b = df.filter(pl.col("year").is_between(*period_b) & pl.col(value_col).is_not_null())
    value_a = a[value_col].mean() if not a.is_empty() else None
    value_b = b[value_col].mean() if not b.is_empty() else None
    delta = None if value_a is None or value_b is None else value_b - value_a
    pct = None if value_a in (None, 0) or value_b is None else delta / value_a * 100
    trend = "indeterminee" if delta is None else ("hausse" if delta > 0 else "baisse" if delta < 0 else "stable")
    return {
        "value_a": value_a,
        "value_b": value_b,
        "delta_absolute": delta,
        "delta_percentage": pct,
        "years_a": a.height,
        "years_b": b.height,
        "trend": trend,
    }


def by_decade(df: pl.DataFrame, value_col: str = "count") -> pl.DataFrame:
    if df.is_empty():
        return df
    return (
        df.with_columns(((pl.col("year") // 10) * 10).alias("decade"))
        .group_by("decade")
        .agg(
            pl.col(value_col).sum().alias("total"),
            pl.col(value_col).mean().alias("mean"),
            pl.col(value_col).max().alias("max"),
            pl.col("rank").median().alias("median_rank"),
            pl.col("year").n_unique().alias("available_years"),
        )
        .sort("decade")
    )


def indexed_base_100(df: pl.DataFrame, value_col: str = "count") -> pl.DataFrame:
    available = df.filter(pl.col(value_col).is_not_null()).sort("year")
    if available.is_empty() or available[value_col][0] in (None, 0):
        return df.with_columns(pl.lit(None).cast(pl.Float64).alias("indexed_base_100"))
    base = available[value_col][0]
    return df.with_columns((pl.col(value_col) / base * 100).alias("indexed_base_100"))

