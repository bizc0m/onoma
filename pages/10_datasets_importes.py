from __future__ import annotations

import shutil
from pathlib import Path

import streamlit as st

from src.config import RAW_DIR
from src.loaders import read_dataset
from src.mapping import auto_mapping, save_mapping, slugify
from src.models import DatasetMeta
from src.normalizer import normalize_dataset
from src.registry import DatasetRegistry
from src.store import write_dataset
from src.ui import page_header
from src.validator import validate_normalized

page_header("Datasets importes")
registry = DatasetRegistry()
st.markdown("Point d'entree du produit: importez un fichier, verifiez le mapping, puis integrez-le en Parquet normalise.")

st.subheader("Registre des datasets")
rows = registry.load()
if rows:
    st.dataframe(
        [
            {
                "dataset": row["dataset_id"],
                "pays": row["country_name"],
                "format": row.get("file_format"),
                "niveau": row["geographic_level"],
                "periode": f"{row.get('period_start') or 'ND'}-{row.get('period_end') or 'ND'}",
                "lignes": row.get("row_count", 0),
                "statut": row.get("status"),
                "source": row.get("source_url", ""),
            }
            for row in rows
        ],
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("Aucun dataset importe.")

uploaded = st.file_uploader("Importer CSV, TSV, JSON, XLSX ou Parquet", accept_multiple_files=False, type=["csv", "tsv", "json", "ndjson", "xlsx", "parquet"])
if uploaded:
    temp = RAW_DIR / "_uploads" / uploaded.name
    temp.parent.mkdir(parents=True, exist_ok=True)
    temp.write_bytes(uploaded.getbuffer())
    df, detection = read_dataset(temp)
    st.subheader("1. Apercu du fichier")
    st.dataframe(df.head(30), use_container_width=True)
    with st.expander("Detection technique"):
        st.json(detection.__dict__)
    proposed = auto_mapping(df.columns)
    st.subheader("2. Mapping des colonnes")
    st.caption("Corrigez manuellement les colonnes si la proposition automatique est incertaine.")
    with st.expander("Mapping propose automatiquement"):
        st.json(proposed)
    with st.form("metadata"):
        st.subheader("3. Metadonnees et integration")
        dataset_id = st.text_input("dataset_id", slugify(Path(uploaded.name).stem))
        dataset_name = st.text_input("Nom du dataset", Path(uploaded.name).stem)
        country_code = st.text_input("Pays ISO-3166 alpha-2", "FR")
        country_name = st.text_input("Nom pays", "France")
        institution = st.text_input("Organisme")
        source_url = st.text_input("URL source")
        geographic_level = st.selectbox("Niveau geographique", ["national", "region", "departement", "canton", "province", "commune", "district", "autre"])
        year_col = st.selectbox("Colonne annee", df.columns, index=max(df.columns.index(proposed["year"]), 0) if proposed.get("year") in df.columns else 0)
        name_col = st.selectbox("Colonne prenom", df.columns, index=max(df.columns.index(proposed["first_name"]), 0) if proposed.get("first_name") in df.columns else 0)
        sex_col = st.selectbox("Colonne sexe", df.columns, index=max(df.columns.index(proposed["sex"]), 0) if proposed.get("sex") in df.columns else 0)
        count_col = st.selectbox("Colonne effectif", df.columns, index=max(df.columns.index(proposed["count"]), 0) if proposed.get("count") in df.columns else 0)
        geo_col = st.selectbox("Colonne code geo optionnelle", [""] + df.columns)
        submitted = st.form_submit_button("Valider et integrer")
    if submitted:
        final_dir = RAW_DIR / country_code / dataset_id
        final_dir.mkdir(parents=True, exist_ok=True)
        final_path = final_dir / uploaded.name
        shutil.copy2(temp, final_path)
        mapping = {"columns": {"year": year_col, "first_name": name_col, "sex": sex_col, "count": count_col}, "geographic_level": geographic_level, "country_code": country_code}
        if geo_col:
            mapping["columns"]["geographic_code"] = geo_col
        meta = DatasetMeta(dataset_id, dataset_name, country_code, country_name, institution=institution, source_url=source_url, local_path=str(final_path), file_format=detection.file_format, delimiter=detection.delimiter, encoding=detection.encoding, geographic_level=geographic_level)
        normalized = normalize_dataset(df, meta, mapping)
        report = validate_normalized(normalized)
        if report.ok:
            write_dataset(dataset_id, normalized)
            meta.row_count = normalized.height
            meta.status = "active"
            meta.validation_summary = report.summary()
            registry.upsert(meta)
            save_mapping(dataset_id, mapping)
            st.success("Dataset integre.")
        else:
            st.error(report.blocking)

st.subheader("Fichiers detectes dans data/raw")
files = [str(path) for path in RAW_DIR.glob("*/*/*") if path.is_file()]
st.write(files or "Aucun fichier detecte")
