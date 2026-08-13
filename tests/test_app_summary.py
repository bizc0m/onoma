from src.queries import dataset_summary


def test_dataset_summary_runs_for_app_header():
    summary = dataset_summary()
    assert {"rows", "datasets", "countries", "territories", "min_year", "max_year"} <= set(summary)
    assert summary["rows"] >= 0

