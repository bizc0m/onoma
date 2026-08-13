from __future__ import annotations

import json

import streamlit as st

from src.models import QueryFilters
from src.querybuilder import compile_boolean_query
from src.queries import query_prenoms
from src.ui import page_header

page_header("Constructeur de requetes")
default = {"schema_version": "1.0", "operator": "AND", "conditions": [{"field": "first_name", "operator": "equals", "value": "Emma"}], "groups": []}
raw = st.text_area("Requete JSON", value=json.dumps(default, ensure_ascii=False, indent=2), height=220)
try:
    tree = json.loads(raw)
    sql, params = compile_boolean_query(tree)
    st.code(f"{sql}\nparams={params}")
    st.download_button("Exporter la requete JSON", raw, "requete_prenoms.json", "application/json")
    st.dataframe(query_prenoms(QueryFilters(boolean_query=tree, limit=1000)), use_container_width=True)
except Exception as exc:
    st.error(f"Requete invalide: {exc}")

