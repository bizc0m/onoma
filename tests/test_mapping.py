from src.mapping import auto_mapping


def test_auto_mapping_and_incomplete():
    mapping = auto_mapping(["annee", "preusuel", "sexe", "nombre"])
    assert mapping["year"] == "annee"
    assert mapping["first_name"] == "preusuel"
    assert auto_mapping(["foo"])["count"] is None

