from __future__ import annotations

import pandas as pd
import polars as pl

from src.loaders import detect_delimiter, detect_encoding, read_dataset


def test_import_csv_tsv_json_xlsx_parquet(tmp_path):
    rows = [{"annee": 2000, "prenom": "Emma", "sexe": "F", "nombre": 10}]
    pd.DataFrame(rows).to_csv(tmp_path / "a.csv", sep=";", index=False, encoding="utf-8-sig")
    pd.DataFrame(rows).to_csv(tmp_path / "a.tsv", sep="\t", index=False, encoding="latin-1")
    pd.DataFrame(rows).to_json(tmp_path / "a.json", orient="records")
    pd.DataFrame(rows).to_excel(tmp_path / "a.xlsx", index=False)
    pl.DataFrame(rows).write_parquet(tmp_path / "a.parquet")
    for name in ["a.csv", "a.tsv", "a.json", "a.xlsx", "a.parquet"]:
        df, detection = read_dataset(tmp_path / name)
        assert df.height == 1
        assert detection.columns


def test_detection_delimiter_encoding_decimal(tmp_path):
    path = tmp_path / "latin.csv"
    path.write_text("annee;prenom;nombre\n2000;André;1,5\n", encoding="latin-1")
    encoding = detect_encoding(path)
    assert encoding in {"latin-1", "cp1252"}
    assert detect_delimiter(path, encoding) == ";"

