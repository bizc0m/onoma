from __future__ import annotations

import openpyxl
import polars as pl

from src.exports import XLSX_SHEETS, export_csv, export_json, export_parquet, export_xlsx, metadata_block


def test_exports_csv_xlsx_json_parquet_metadata(tmp_path):
    df = pl.DataFrame({"year": [2000], "first_name": ["Emma"], "count": [10]})
    meta = metadata_block(datasets=["demo"], filters={"name": "Emma"})
    csv_path = export_csv(df, tmp_path / "out.csv", meta)
    json_path = export_json(df, tmp_path / "out.json", meta)
    parquet_path = export_parquet(df, tmp_path / "out.parquet")
    xlsx_path = export_xlsx(df, tmp_path / "out.xlsx", meta)
    assert csv_path.read_text(encoding="utf-8").startswith("# metadata=")
    assert "metadata" in json_path.read_text(encoding="utf-8")
    assert pl.read_parquet(parquet_path).height == 1
    wb = openpyxl.load_workbook(xlsx_path)
    assert set(XLSX_SHEETS).issubset(set(wb.sheetnames))

