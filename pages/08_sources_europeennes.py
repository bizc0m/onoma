from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from src.config import load_yaml
from src.ui import page_header

page_header("Sources europeennes")
rows = load_yaml("sources.yml", {}).get("sources", [])
df = pd.DataFrame(rows)
country = st.text_input("Recherche pays/source")
if country:
    mask = df.astype(str).apply(lambda col: col.str.contains(country, case=False, na=False)).any(axis=1)
    df = df[mask]
st.dataframe(df, use_container_width=True)
st.download_button("Exporter CSV", df.to_csv(index=False), "sources_europeennes.csv", "text/csv")
st.download_button("Exporter JSON", json.dumps(rows, ensure_ascii=False, indent=2), "sources_europeennes.json", "application/json")
st.caption("Catalogue documentaire uniquement. Une source documentee n'est pas integree tant qu'un fichier utilisateur n'a pas ete importe.")

