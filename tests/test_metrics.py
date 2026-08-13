import polars as pl

from src.metrics import all_peaks, by_decade, indexed_base_100, progression


def sample():
    return pl.DataFrame({"year": [2000, 2001, 2002], "count": [0, 10, 10], "frequency_per_10000": [None, 50.0, 50.0], "rank": [3, 1, 1]})


def test_frequency_peaks_ties_progression_zero_base():
    peaks = all_peaks(sample())
    assert peaks["peak_count"]["years"] == [2001, 2002]
    assert peaks["best_rank"]["years"] == [2001, 2002]
    prog = progression(sample(), (2000, 2000), (2001, 2002))
    assert prog["delta_percentage"] is None


def test_decade_and_index():
    assert by_decade(sample())["available_years"][0] == 3
    assert indexed_base_100(sample())["indexed_base_100"].null_count() == 3

