from src.etymology import facets, lookup, lookup_many, search


def test_etymology_lookup_and_search_facets():
    gabriel = lookup("Gabriel")
    assert gabriel["language_origin"] == "hebraique"
    assert "islam" in gabriel["religious_tradition"]
    assert lookup_many(["Emma", "Inconnu"])[1]["status"]
    assert search(religious_tradition="christianisme")
    assert "religious_tradition" in facets()

