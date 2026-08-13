import pytest

from src.querybuilder import compile_boolean_query


def test_boolean_and_or_except_nested():
    tree = {
        "operator": "AND",
        "conditions": [{"field": "first_name", "operator": "equals", "value": "Emma"}],
        "groups": [{"operator": "OR", "conditions": [{"field": "year", "operator": "between", "value": [2000, 2020]}], "groups": []}],
    }
    sql, params = compile_boolean_query(tree)
    assert "first_name = ?" in sql
    assert params == ["Emma", 2000, 2020]
    sql, _ = compile_boolean_query({"operator": "SAUF", "conditions": [{"field": "sex", "operator": "equals", "value": "M"}, {"field": "country_code", "operator": "equals", "value": "FR"}]})
    assert "AND NOT" in sql


def test_sql_injection_field_rejected_value_parameterized():
    sql, params = compile_boolean_query({"operator": "AND", "conditions": [{"field": "first_name", "operator": "equals", "value": "Emma'; DROP TABLE prenoms; --"}]})
    assert "DROP TABLE" not in sql
    assert "DROP TABLE" in params[0]
    with pytest.raises(ValueError):
        compile_boolean_query({"operator": "AND", "conditions": [{"field": "first_name; DROP", "operator": "equals", "value": "x"}]})

