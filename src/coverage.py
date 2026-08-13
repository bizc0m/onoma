from __future__ import annotations

import polars as pl


def common_period(df: pl.DataFrame, country_codes: list[str]) -> dict:
    spans = []
    for code in country_codes:
        sub = df.filter(pl.col("country_code") == code)
        if sub.is_empty():
            spans.append({"country_code": code, "has_data": False})
        else:
            spans.append({"country_code": code, "has_data": True, "start": sub["year"].min(), "end": sub["year"].max()})
    available = [s for s in spans if s.get("has_data")]
    if not available:
        return {"period_start": None, "period_end": None, "coverage": 0, "excluded": country_codes, "status": "missing"}
    start = max(s["start"] for s in available)
    end = min(s["end"] for s in available)
    excluded = [s["country_code"] for s in spans if not s.get("has_data") or s.get("end", -1) < start or s.get("start", 9999) > end]
    coverage = (len(country_codes) - len(excluded)) / max(len(country_codes), 1) * 100
    status = "comparable" if coverage == 100 and start <= end else "partial" if coverage > 0 else "not_comparable"
    return {"period_start": start if start <= end else None, "period_end": end if start <= end else None, "coverage": coverage, "excluded": excluded, "status": status}

