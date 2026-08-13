from __future__ import annotations

import polars as pl

from .config import ALLOWED_SORT_COLUMNS
from .models import QueryFilters
from .normalizer import normalize_name
from .querybuilder import compile_boolean_query
from .store import connect


def query_prenoms(filters: QueryFilters) -> pl.DataFrame:
    where = []
    params = []
    if filters.dataset_ids:
        where.append(f"source_id IN ({','.join(['?'] * len(filters.dataset_ids))})")
        params.extend(filters.dataset_ids)
    if filters.names:
        if filters.group_variants:
            where.append(f"first_name_normalized IN ({','.join(['?'] * len(filters.names))})")
            params.extend([normalize_name(name) for name in filters.names])
        else:
            name_parts = []
            for name in filters.names:
                name_parts.append("first_name ILIKE ?")
                params.append(name)
            where.append("(" + " OR ".join(name_parts) + ")")
    if filters.sex:
        where.append("sex = ?")
        params.append(filters.sex)
    if filters.year_start is not None:
        where.append("year >= ?")
        params.append(filters.year_start)
    if filters.year_end is not None:
        where.append("year <= ?")
        params.append(filters.year_end)
    if filters.country_codes:
        where.append(f"country_code IN ({','.join(['?'] * len(filters.country_codes))})")
        params.extend(filters.country_codes)
    if filters.geographic_level:
        where.append("geographic_level = ?")
        params.append(filters.geographic_level)
    if filters.geographic_codes:
        where.append(f"geographic_code IN ({','.join(['?'] * len(filters.geographic_codes))})")
        params.extend(filters.geographic_codes)
    if filters.decades:
        decade_ranges = []
        for decade in filters.decades:
            decade_ranges.append("(year BETWEEN ? AND ?)")
            params.extend([decade, decade + 9])
        where.append("(" + " OR ".join(decade_ranges) + ")")
    boolean_sql, boolean_params = compile_boolean_query(filters.boolean_query)
    where.append(boolean_sql)
    params.extend(boolean_params)
    if not filters.include_missing:
        where.append("(count IS NOT NULL OR suppressed = TRUE)")
    sort = filters.sort if filters.sort in ALLOWED_SORT_COLUMNS else "year"
    limit = max(1, min(int(filters.limit or 1000), 100000))
    offset = max(0, int(filters.offset or 0))
    sql = f"SELECT * FROM prenoms WHERE {' AND '.join(where)} ORDER BY {sort} LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    return connect().execute(sql, params).pl()


def top_n(year: int, sex: str | None = None, country_code: str | None = None, n: int = 10) -> pl.DataFrame:
    params: list = [year]
    where = ["year = ?", "count IS NOT NULL"]
    if sex:
        where.append("sex = ?")
        params.append(sex)
    if country_code:
        where.append("country_code = ?")
        params.append(country_code)
    sql = f"""
        SELECT first_name, country_code, sex, SUM(count) AS count
        FROM prenoms WHERE {' AND '.join(where)}
        GROUP BY first_name, country_code, sex
        ORDER BY count DESC LIMIT ?
    """
    params.append(n)
    return connect().execute(sql, params).pl()


def available_values(column: str, limit: int = 1000) -> list[str]:
    if column not in ALLOWED_SORT_COLUMNS:
        raise ValueError(f"Colonne non autorisee: {column}")
    sql = f"SELECT DISTINCT {column} FROM prenoms WHERE {column} IS NOT NULL ORDER BY {column} LIMIT ?"
    rows = connect().execute(sql, [limit]).fetchall()
    return [row[0] for row in rows if row[0] is not None]


def available_geographic_codes(level: str, limit: int = 1000) -> list[str]:
    sql = """
        SELECT DISTINCT geographic_code
        FROM prenoms
        WHERE geographic_level = ? AND geographic_code IS NOT NULL
        ORDER BY geographic_code
        LIMIT ?
    """
    rows = connect().execute(sql, [level, limit]).fetchall()
    return [row[0] for row in rows if row[0] is not None]


def popular_names(year: int | None = None, sex: str | None = None, n: int = 50) -> list[str]:
    params = []
    where = ["count IS NOT NULL"]
    if year is not None:
        where.append("year = ?")
        params.append(year)
    if sex:
        where.append("sex = ?")
        params.append(sex)
    sql = f"""
        SELECT first_name, SUM(count) AS total_count
        FROM prenoms
        WHERE {' AND '.join(where)}
        GROUP BY first_name
        ORDER BY total_count DESC
        LIMIT ?
    """
    params.append(n)
    return [row[0] for row in connect().execute(sql, params).fetchall()]


def name_suggestions(sex: str | None = None, n: int = 2500) -> list[str]:
    params = []
    where = ["count IS NOT NULL"]
    if sex:
        where.append("sex = ?")
        params.append(sex)
    sql = f"""
        SELECT first_name, SUM(count) AS total_count
        FROM prenoms
        WHERE {' AND '.join(where)}
        GROUP BY first_name
        ORDER BY total_count DESC
        LIMIT ?
    """
    params.append(n)
    return [row[0] for row in connect().execute(sql, params).fetchall()]


def dataset_summary() -> dict:
    con = connect()
    row = con.execute(
        """
        SELECT COUNT(*) AS row_count,
               COUNT(DISTINCT source_id) AS dataset_count,
               COUNT(DISTINCT country_code) AS country_count,
               COUNT(DISTINCT geographic_code) AS territory_count,
               MIN(year) AS min_year,
               MAX(year) AS max_year
        FROM prenoms
        """
    ).fetchone()
    return {
        "rows": row[0] or 0,
        "datasets": row[1] or 0,
        "countries": row[2] or 0,
        "territories": row[3] or 0,
        "min_year": row[4],
        "max_year": row[5],
    }
