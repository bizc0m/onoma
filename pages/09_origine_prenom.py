from __future__ import annotations

import streamlit as st

from src.etymology import external_links, facets, lookup, search
from src.queries import name_suggestions
from src.ui import color_map, config_actions, hydrate_state_from_query, names_csv_input, page_header, query_value, removable_names_control, set_bookmark_query

page_header("Culture, origine, religion")
st.caption("Catalogue local separe des statistiques. Ne jamais deduire une origine personnelle ou une religion depuis un prenom.")

tab_names, tab_search = st.tabs(["Par prenom", "Recherche culturelle"])

with tab_names:
    suggestions = name_suggestions(n=2500)
    url_names = query_value("names")
    hydrate_state_from_query("origin_names_csv", url_names)
    names, _ = names_csv_input("Prenoms separes par des virgules", suggestions, default=["EMMA"], key="origin_names_csv", max_names=12)
    removable_names_control(names, "origin_names_csv", color_map(names), suggestions, max_names=12)
    if names:
        st.markdown(f"[Voir la carte ontologique](/ontologie_prenoms?names={','.join(names)})")
    config_actions({"page": "origine_prenom", "names": names}, "config_origine_prenom")
    for name in names:
        entry = lookup(name)
        st.subheader(name)
        if "status" in entry:
            st.info(entry["status"])
            st.write(external_links(name))
        else:
            cols = st.columns(4)
            cols[0].metric("Origine linguistique", entry.get("language_origin") or "ND")
            cols[1].metric("Culture", entry.get("cultural_origin") or "ND")
            cols[2].metric("Tradition religieuse", entry.get("religious_tradition") or "ND")
            cols[3].metric("Confiance", entry.get("confidence") or "ND")
            st.write(entry.get("meaning", ""))
            st.caption(f"Source: {entry.get('dictionary_url') or entry.get('etymology_source') or 'catalogue local'}")
            with st.expander("Detail catalogue"):
                st.json(entry)

with tab_search:
    f = facets()
    url_text = query_value("text")
    url_language = query_value("language")
    url_culture = query_value("culture")
    url_religion = query_value("religion")
    url_confidence = query_value("confidence")
    language_options = [""] + f["language_origin"]
    culture_options = [""] + f["cultural_origin"]
    religion_options = [""] + f["religious_tradition"]
    confidence_options = [""] + f["confidence"]
    text = st.text_input("Recherche texte", url_text)
    language = st.selectbox("Origine linguistique", language_options, index=language_options.index(url_language) if url_language in language_options else 0)
    culture = st.selectbox("Culture", culture_options, index=culture_options.index(url_culture) if url_culture in culture_options else 0)
    religion = st.selectbox("Tradition religieuse", religion_options, index=religion_options.index(url_religion) if url_religion in religion_options else 0)
    confidence = st.selectbox("Niveau de confiance", confidence_options, index=confidence_options.index(url_confidence) if url_confidence in confidence_options else 0)
    results = search(text=text, language_origin=language or None, cultural_origin=culture or None, religious_tradition=religion or None, confidence=confidence or None)
    config_actions(
        {
            "page": "recherche_culture_origine_religion",
            "text": text,
            "language_origin": language or None,
            "cultural_origin": culture or None,
            "religious_tradition": religion or None,
            "confidence": confidence or None,
        },
        "config_recherche_culture_origine_religion",
    )
    if not results:
        st.info("Aucune entree documentee dans le catalogue local.")
    else:
        st.dataframe(
            [
                {
                    "prenom": row.get("first_name"),
                    "origine linguistique": row.get("language_origin"),
                    "culture": row.get("cultural_origin"),
                    "tradition religieuse": row.get("religious_tradition"),
                    "sens": row.get("meaning"),
                    "confiance": row.get("confidence"),
                    "source": row.get("dictionary_url") or row.get("etymology_source"),
                }
                for row in results
            ],
            use_container_width=True,
            hide_index=True,
        )

set_bookmark_query(
    {
        "names": ",".join(names),
        "text": text,
        "language": language,
        "culture": culture,
        "religion": religion,
        "confidence": confidence,
    }
)
