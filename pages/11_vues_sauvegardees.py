from __future__ import annotations

import json

import streamlit as st

from src.models import SavedView
from src.registry import DatasetRegistry
from src.views import duplicate_view, list_views, load_view, missing_datasets, save_view
from src.ui import page_header

page_header("Vues sauvegardees")
name = st.text_input("Nom de la vue", "Vue Emma")
description = st.text_area("Description", "")
if st.button("Enregistrer"):
    path = save_view(SavedView(name=name, description=description, names=["Emma"]))
    st.success(f"Vue enregistree: {path.name}")
views = list_views()
st.dataframe(views, use_container_width=True)
view_id = st.text_input("Charger view_id")
if view_id:
    view = load_view(view_id)
    st.json(view)
    available = {row["dataset_id"] for row in DatasetRegistry().load()}
    missing = missing_datasets(view, available)
    if missing:
        st.warning(f"Datasets manquants: {', '.join(missing)}")
    st.download_button("Exporter JSON", json.dumps(view, ensure_ascii=False, indent=2), f"{view_id}.json", "application/json")
    if st.button("Dupliquer"):
        st.json(duplicate_view(view_id, f"{view.get('name', view_id)} copie"))

