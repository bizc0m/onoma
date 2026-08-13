from src.ontology import annotated_rows, association_candidates, load_ontology, ontology_rows


def test_ontology_loads_dimensions():
    data = load_ontology()
    assert "dimensions" in data
    assert "language_origin" in data["dimensions"]
    assert ontology_rows()


def test_ontology_annotates_known_names():
    rows = annotated_rows(["Emma", "Gabriel", "Mohamed"])
    by_name = {row["prenom"].lower(): row for row in rows}
    assert by_name["emma"]["origine linguistique"] != "ND"
    assert "hebraique" in by_name["gabriel"]["origine linguistique"]
    assert "arabe" in by_name["mohamed"]["origine linguistique"]


def test_ontology_association_candidates_are_reasoned():
    rows = association_candidates(["Gabriel", "Marie", "Mohamed"], limit=10)
    assert rows
    assert all(row["score"] > 0 and row["raisons"] for row in rows)
