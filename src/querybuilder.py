from __future__ import annotations

from typing import Any

ALLOWED_FIELDS = {
    "first_name",
    "first_name_normalized",
    "sex",
    "year",
    "country_code",
    "geographic_code",
    "geographic_level",
    "count",
    "frequency_per_10000",
    "rank",
    "source_id",
    "comparability_status",
    "suppressed",
}

OPS = {
    "equals": "=",
    "not_equals": "!=",
    "gt": ">",
    "lt": "<",
    "gte": ">=",
    "lte": "<=",
}


def compile_boolean_query(tree: dict[str, Any] | None) -> tuple[str, list[Any]]:
    if not tree:
        return "1=1", []
    sql, params = _compile_group(tree, depth=0)
    return sql or "1=1", params


def _compile_group(group: dict[str, Any], depth: int) -> tuple[str, list[Any]]:
    if depth > 3:
        raise ValueError("Groupes imbriques limites a 3 niveaux")
    operator = str(group.get("operator", "AND")).upper()
    if operator not in {"AND", "OR", "EXCEPT", "SAUF"}:
        raise ValueError(f"Operateur logique non autorise: {operator}")
    joiner = " AND NOT " if operator in {"EXCEPT", "SAUF"} else f" {operator} "
    parts: list[str] = []
    params: list[Any] = []
    for condition in group.get("conditions", []):
        sql, values = _compile_condition(condition)
        parts.append(f"({sql})")
        params.extend(values)
    for child in group.get("groups", []):
        sql, values = _compile_group(child, depth + 1)
        parts.append(f"({sql})")
        params.extend(values)
    return (joiner.join(parts) if parts else "1=1"), params


def _compile_condition(condition: dict[str, Any]) -> tuple[str, list[Any]]:
    field = condition.get("field")
    if field not in ALLOWED_FIELDS:
        raise ValueError(f"Champ non autorise: {field}")
    op = condition.get("operator")
    value = condition.get("value")
    if op in OPS:
        return f"{field} {OPS[op]} ?", [value]
    if op == "contains":
        return f"{field} ILIKE ?", [f"%{value}%"]
    if op == "starts_with":
        return f"{field} ILIKE ?", [f"{value}%"]
    if op == "in":
        values = list(value or [])
        if not values:
            return "1=0", []
        return f"{field} IN ({','.join(['?'] * len(values))})", values
    if op == "between":
        low, high = value
        return f"{field} BETWEEN ? AND ?", [low, high]
    if op == "is_available":
        return f"{field} IS NOT NULL", []
    if op == "is_missing":
        return f"{field} IS NULL", []
    raise ValueError(f"Operateur non autorise: {op}")

