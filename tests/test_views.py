from src.models import SavedView
from src.views import duplicate_view, load_view, missing_datasets, save_view


def test_save_load_duplicate_missing_dataset():
    view = SavedView(name="Test", dataset_ids=["a", "missing"], names=["Emma"])
    save_view(view)
    loaded = load_view(view.view_id)
    assert loaded["name"] == "Test"
    assert missing_datasets(loaded, {"a"}) == ["missing"]
    copy = duplicate_view(view.view_id, "Copy")
    assert copy["name"] == "Copy"

