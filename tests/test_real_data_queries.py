from src.queries import available_geographic_codes, available_values, popular_names


def test_dynamic_choices_for_real_pages():
    countries = available_values("country_code")
    assert "FR" in countries
    names = popular_names(year=2025, sex="F", n=20)
    assert names
    assert available_geographic_codes("departement", 5)
