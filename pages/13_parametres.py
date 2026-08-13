from __future__ import annotations

import streamlit as st

from src.config import DATA_DIR, ROOT
from src.ui import page_header

page_header("Parametres")
st.write("Racine projet", str(ROOT))
st.write("Donnees", str(DATA_DIR))
st.checkbox("Regrouper les variantes par defaut", value=False)
st.number_input("Limite de lignes affichees", min_value=100, max_value=100000, value=1000, step=100)
st.caption("Aucune donnee n'est telechargee automatiquement. Les URLs sont documentaires.")

