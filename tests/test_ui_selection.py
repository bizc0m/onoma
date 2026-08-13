from src.ui import _append_suggestion, _remove_suggestion, hydrate_state_from_query, names_csv_input, names_multiselect, parse_names_csv


def test_ui_module_imports_selection_helpers():
    assert callable(names_multiselect)
    assert callable(names_csv_input)


def test_parse_names_csv_canonicalizes_and_limits():
    names, unknown = parse_names_csv("emma, louise, gabriel, a, b, c, d", ["EMMA", "LOUISE", "GABRIEL"])
    assert names == ["EMMA", "LOUISE", "GABRIEL", "A", "B", "C"]
    assert unknown == ["A", "B", "C"]


def test_parse_names_csv_accepts_twelve_when_requested():
    raw = "a,b,c,d,e,f,g,h,i,j,k,l,m"
    names, _ = parse_names_csv(raw, max_names=12)
    assert names == ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L"]


def test_append_suggestion_updates_comma_field(monkeypatch):
    state = {"compare_names_csv": "EMMA, LOUISE"}
    monkeypatch.setattr("src.ui.st.session_state", state)
    _append_suggestion("compare_names_csv", "GABRIEL", ["EMMA", "LOUISE", "GABRIEL"])
    assert state["compare_names_csv"] == "EMMA, LOUISE, GABRIEL"


def test_append_suggestion_marks_new_name_visible(monkeypatch):
    state = {"compare_names_csv": "EMMA"}
    monkeypatch.setattr("src.ui.st.session_state", state)
    _append_suggestion("compare_names_csv", "GABRIEL", ["EMMA", "GABRIEL"], visible_key="compare_visible")
    assert state["compare_names_csv"] == "EMMA, GABRIEL"
    assert state["compare_visible_gabriel"] is True


def test_append_suggestion_uses_requested_limit(monkeypatch):
    state = {"compare_names_csv": "A, B, C, D, E, F"}
    monkeypatch.setattr("src.ui.st.session_state", state)
    _append_suggestion("compare_names_csv", "G", [], max_names=12)
    assert state["compare_names_csv"] == "A, B, C, D, E, F, G"


def test_remove_suggestion_updates_comma_field(monkeypatch):
    state = {"compare_names_csv": "EMMA, LOUISE, GABRIEL"}
    monkeypatch.setattr("src.ui.st.session_state", state)
    _remove_suggestion("compare_names_csv", "LOUISE", ["EMMA", "LOUISE", "GABRIEL"])
    assert state["compare_names_csv"] == "EMMA, GABRIEL"


def test_remove_suggestion_marks_name_not_visible(monkeypatch):
    state = {"compare_names_csv": "EMMA, LOUISE", "compare_visible_louise": True}
    monkeypatch.setattr("src.ui.st.session_state", state)
    _remove_suggestion("compare_names_csv", "LOUISE", ["EMMA", "LOUISE"], visible_key="compare_visible")
    assert state["compare_names_csv"] == "EMMA"
    assert state["compare_visible_louise"] is False


def test_query_hydration_does_not_overwrite_after_same_url(monkeypatch):
    state = {}
    monkeypatch.setattr("src.ui.st.session_state", state)
    hydrate_state_from_query("compare_names_csv", "EMMA,GABRIEL")
    state["compare_names_csv"] = "EMMA, GABRIEL, LOUISE"
    hydrate_state_from_query("compare_names_csv", "EMMA,GABRIEL")
    assert state["compare_names_csv"] == "EMMA, GABRIEL, LOUISE"
