from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.ontology import annotated_rows, association_candidates, load_external_cache, ontology_rows
from src.queries import name_suggestions
from src.ui import config_actions, hydrate_state_from_query, names_csv_input, page_header, query_value, removable_names_control, color_map

page_header("Ontologie des prenoms")
st.caption(
    "Ontologie documentaire: origine linguistique, aire culturelle, groupes d'usage, tradition et periode. "
    "Ces informations decrivent les prenoms et les sources, jamais l'identite d'une personne."
)

url_names = query_value("names")
hydrate_state_from_query("ontology_names_csv", url_names)
suggestions = name_suggestions(n=2500)
names, _ = names_csv_input("Prenoms separes par des virgules", suggestions, default=["EMMA", "GABRIEL", "MOHAMED"], key="ontology_names_csv", max_names=12)
removable_names_control(names, "ontology_names_csv", color_map(names), suggestions, max_names=12)

config = {"page": "ontologie_prenoms", "names": names}
config_actions(config, "config_ontologie_prenoms")

tab_map, tab_assoc, tab_sources, tab_schema = st.tabs(["Carte", "Associations", "Sources externes", "Schema"])

with tab_map:
    rows = annotated_rows(names)
    st.dataframe(
        rows,
        use_container_width=True,
        hide_index=True,
        column_config={"source": st.column_config.LinkColumn("source")},
    )
    links = []
    labels = []
    source = []
    target = []
    values = []
    index: dict[str, int] = {}

    def node(label: str) -> int:
        if label not in index:
            index[label] = len(labels)
            labels.append(label)
        return index[label]

    for row in rows:
        name_idx = node(row["prenom"])
        for dimension in ["origine linguistique", "aire culturelle", "groupe usage / peuple documentaire", "tradition", "periode"]:
            raw = row[dimension]
            if raw == "ND":
                continue
            for value in [part.strip() for part in raw.split(",") if part.strip()]:
                dim_idx = node(f"{dimension}: {value}")
                source.append(name_idx)
                target.append(dim_idx)
                values.append(1)
    if source:
        fig = go.Figure(
            data=[
                go.Sankey(
                    node={"label": labels, "pad": 12, "thickness": 14},
                    link={"source": source, "target": target, "value": values},
                )
            ]
        )
        fig.update_layout(height=520, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Pas assez de facettes documentees pour dessiner une carte.")

with tab_assoc:
    rows = association_candidates(names, limit=100)
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info("Aucune association documentaire robuste sur cette selection.")

with tab_sources:
    cache = load_external_cache()
    st.metric("Prenoms dans le cache externe", len(cache.get("names", {})))
    st.caption("Wikidata est utilise comme cache documentaire; Wiktionnaire, Behind the Name et Lexilogos restent des liens de verification.")
    source_rows = []
    for name, record in cache.get("names", {}).items():
        first = (record.get("wikidata_results") or [{}])[0]
        source_rows.append(
            {
                "prenom": name,
                "wikidata": first.get("url") or "",
                "label": first.get("label") or "",
                "description": first.get("description") or "",
                "wiktionnaire": (record.get("external_links") or {}).get("wiktionary_fr", ""),
                "behind the name": (record.get("external_links") or {}).get("behind_the_name", ""),
            }
        )
    st.dataframe(
        source_rows,
        use_container_width=True,
        hide_index=True,
        column_config={
            "wikidata": st.column_config.LinkColumn("wikidata"),
            "wiktionnaire": st.column_config.LinkColumn("wiktionnaire"),
            "behind the name": st.column_config.LinkColumn("behind the name"),
        },
    )

with tab_schema:
    st.dataframe(ontology_rows(), use_container_width=True, hide_index=True)
