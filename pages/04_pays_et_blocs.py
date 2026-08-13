from __future__ import annotations

import polars as pl
import streamlit as st

from src.blocks import aggregate_block
from src.config import load_yaml
from src.coverage import common_period
from src.models import QueryFilters
from src.queries import available_values, query_prenoms
from src.ui import page_header

page_header("Pays et blocs")
active_countries = available_values("country_code", limit=100)
countries = st.multiselect("Pays actifs", active_countries, default=active_countries)
if len(countries) < 2:
    st.info("Un seul pays actif pour le moment. Les comparaisons internationales seront utiles apres import d'autres sources reelles.")
df = query_prenoms(QueryFilters(country_codes=countries, limit=100000))
st.subheader("Periode commune")
st.json(common_period(df, countries))
blocks = [b["block_id"] for b in load_yaml("country_blocks.yml", {}).get("blocks", [])]
block_id = st.selectbox("Bloc", blocks)
method = st.radio("Methode", ["weighted_frequency", "country_mean"], horizontal=True)
st.json(aggregate_block(df, block_id, method))
st.caption("Un bloc exclut les pays sans donnees; ils ne sont jamais remplaces par zero.")
