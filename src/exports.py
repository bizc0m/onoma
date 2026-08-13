from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import polars as pl

from .config import OUTPUTS_DIR

XLSX_SHEETS = ["donnees_filtrees", "statistiques", "pics_popularite", "sources", "methodologie", "qualite"]


def export_basename(scope: str, names: list[str], period: str, ext: str) -> Path:
    safe_names = "-".join(n.lower() for n in names) or "selection"
    date = datetime.now().date().isoformat()
    return OUTPUTS_DIR / f"prenoms_{scope}_{safe_names}_{period}_{date}.{ext}"


def metadata_block(**kwargs: Any) -> dict[str, Any]:
    return {"exported_at": datetime.now().isoformat(timespec="seconds"), **kwargs}


def export_csv(df: pl.DataFrame, path: Path, metadata: dict | None = None) -> Path:
    header = ""
    if metadata:
        header = "# metadata=" + json.dumps(metadata, ensure_ascii=False) + "\n"
    path.write_text(header + df.write_csv(), encoding="utf-8")
    return path


def export_json(df: pl.DataFrame, path: Path, metadata: dict | None = None) -> Path:
    payload = {"metadata": metadata or {}, "rows": df.to_dicts()}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def export_parquet(df: pl.DataFrame, path: Path) -> Path:
    df.write_parquet(path)
    return path


def export_xlsx(df: pl.DataFrame, path: Path, metadata: dict | None = None) -> Path:
    rows = df.to_pandas()
    with pd.ExcelWriter(path, engine="xlsxwriter") as writer:
        rows.to_excel(writer, sheet_name="donnees_filtrees", index=False)
        pd.DataFrame([metadata or {}]).to_excel(writer, sheet_name="statistiques", index=False)
        pd.DataFrame(columns=["type", "years", "value"]).to_excel(writer, sheet_name="pics_popularite", index=False)
        pd.DataFrame((metadata or {}).get("sources", [])).to_excel(writer, sheet_name="sources", index=False)
        pd.DataFrame([{"methodologie": "Donnees de prenoms attribues aux nouveau-nes; comparaisons a lire avec prudence."}]).to_excel(writer, sheet_name="methodologie", index=False)
        pd.DataFrame((metadata or {}).get("quality", [{"status": "Non disponible"}])).to_excel(writer, sheet_name="qualite", index=False)
    return path


def simple_figure(df: pl.DataFrame, x: str = "year", y: str = "count") -> go.Figure:
    fig = go.Figure()
    if not df.is_empty() and x in df.columns and y in df.columns:
        for key, group in df.group_by(["first_name", "country_code"], maintain_order=True):
            label = " - ".join(str(v) for v in key)
            fig.add_scatter(x=group[x].to_list(), y=group[y].to_list(), mode="lines+markers", name=label, connectgaps=False)
    fig.update_layout(template="plotly_white", title="Evolution des prenoms")
    return fig


def export_figure(fig: go.Figure, path: Path) -> Path:
    ext = path.suffix.lower()
    if ext == ".html":
        fig.write_html(path, include_plotlyjs="cdn")
    elif ext in {".png", ".svg"}:
        fig.write_image(path)
    else:
        raise ValueError(f"Format graphique non pris en charge: {ext}")
    return path

