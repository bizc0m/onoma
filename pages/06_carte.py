from __future__ import annotations

import streamlit as st

from src.geography import geography_available, unavailable_message
from src.models import QueryFilters
from src.queries import name_suggestions, query_prenoms
from src.ui import color_map, colored_selection, config_actions, measure_select, names_csv_input, page_header, readable_dataframe

page_header("Carte")
level = st.selectbox("Niveau geographique", ["departement", "region", "country"])
suggestions = name_suggestions()
names, _ = names_csv_input("Prenoms separes par des virgules", suggestions, default=["EMMA"], key="map_names_csv")
name_colors = color_map(names)
colored_selection(names, name_colors, "Prenoms selectionnes")
measure = measure_select(default="count")
config_actions({"page": "carte", "names": names, "level": level, "measure": measure}, "config_carte")
if not geography_available(level):
    st.warning(unavailable_message(level))
    readable_dataframe(query_prenoms(QueryFilters(names=names or None, geographic_level=level if level != "country" else "national", measure=measure, limit=500)))
else:
    st.info("GeoJSON detecte. Ajoutez ici votre choroplethe Plotly selon le niveau choisi.")
