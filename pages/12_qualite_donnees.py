from __future__ import annotations

import polars as pl
import streamlit as st

from src.registry import DatasetRegistry
from src.store import parquet_path
from src.ui import page_header
from src.validator import validate_normalized

page_header("Qualite des donnees")
for row in DatasetRegistry().load():
    st.subheader(row["dataset_id"])
    path = parquet_path(row["dataset_id"])
    if not path.exists():
        st.error("Parquet normalise absent")
        continue
    report = validate_normalized(pl.read_parquet(path), row.get("period_start"), row.get("period_end"))
    st.write(report.summary())
    st.write("Blocages", report.blocking)
    st.write("Avertissements", report.warnings)
    st.json(report.completeness)

