from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.etymology import lookup_many
from src.metrics import all_peaks
from src.models import QueryFilters
from src.queries import name_suggestions, query_prenoms
from src.ui import MEASURE_LABELS, color_map, colored_selection, config_actions, encode_query_list, hydrate_state_from_query, measure_select, names_csv_input, page_header, query_value, readable_dataframe, removable_names_control, set_bookmark_query, visible_names_control

page_header("Exploration d'un prenom")
st.markdown("Choisissez un prenom, une periode et une mesure. Les trous dans une courbe indiquent une donnee absente ou masquee, pas zero.")

filters_box, reading_box = st.columns([1, 1])
sex_options = ["", "F", "M", "U"]
level_options = ["national", "region", "departement"]
measure_options = list(MEASURE_LABELS.keys())
url_names = query_value("names")
url_sex = query_value("sex")
url_level = query_value("level", "national")
url_measure = query_value("measure", "frequency_per_10000")
url_variants = query_value("variants", "0")
url_visible = query_value("visible")
max_names = 12
try:
    url_from = int(query_value("from", "2000"))
    url_to = int(query_value("to", "2025"))
except ValueError:
    url_from, url_to = 2000, 2025
url_from = max(1900, min(url_from, 2025))
url_to = max(1900, min(url_to, 2025))
if url_from > url_to:
    url_from, url_to = url_to, url_from
hydrate_state_from_query("explore_names_csv", url_names)
with filters_box:
    sex = st.selectbox("Sexe", sex_options, index=sex_options.index(url_sex) if url_sex in sex_options else 0, format_func=lambda x: {"": "Tous", "F": "Filles", "M": "Garcons", "U": "Non ventile"}[x])
    suggestions = name_suggestions(sex=sex or None)
    names, _ = names_csv_input("Prenoms separes par des virgules", suggestions, default=[st.session_state.get("name", "EMMA")], key="explore_names_csv", max_names=max_names, visible_key="explore_visible")
    group_variants = st.checkbox("Recherche accent-insensible / variantes", value=url_variants in {"1", "true", "True", "yes"})
    geographic_level = st.selectbox("Niveau", level_options, index=level_options.index(url_level) if url_level in level_options else 0, format_func=lambda x: {"national": "France entiere", "region": "Regions", "departement": "Departements"}[x])
    year_start, year_end = st.slider("Periode", 1900, 2025, (url_from, url_to))
    measure = measure_select(default=url_measure if url_measure in measure_options else "frequency_per_10000")
    name_colors = color_map(names)
    colored_selection(names, name_colors, "Prenoms dans le graphique")
    removable_names_control(names, "explore_names_csv", name_colors, suggestions, max_names=max_names, visible_key="explore_visible")
    visible_names = visible_names_control(names, name_colors, url_visible, "explore_visible")
with reading_box:
    st.markdown("**Comment lire cette page**")
    st.caption("Le nombre brut depend de la taille du pays ou du territoire. La frequence pour 10 000 sert mieux aux comparaisons, mais seulement si les sources sont comparables.")

if st.button("Reinitialiser les filtres"):
    st.session_state.clear()
config = {
    "page": "exploration_prenom",
    "names": names,
    "sex": sex or None,
    "year_start": year_start,
    "year_end": year_end,
    "measure": measure,
    "geographic_level": geographic_level,
    "group_variants": group_variants,
    "visible_names": visible_names,
}
set_bookmark_query(
    {
        "names": ",".join(names),
        "visible": encode_query_list(visible_names),
        "sex": sex,
        "level": geographic_level,
        "from": year_start,
        "to": year_end,
        "measure": measure,
        "variants": 1 if group_variants else 0,
    }
)
config_actions(config, "config_exploration_prenom")
if not names:
    st.info("Saisissez au moins un prenom, par exemple: EMMA, LOUISE")
    st.stop()
filters = QueryFilters(names=names, sex=sex or None, year_start=year_start, year_end=year_end, geographic_level=geographic_level, measure=measure, group_variants=group_variants, sort="year", limit=10000)
df = query_prenoms(filters)
if df.is_empty():
    st.info("Non disponible")
else:
    if geographic_level != "national":
        st.caption("Le graphique affiche une courbe par prenom et territoire. Limitez la selection si elle devient trop dense.")
    pdf = df.to_pandas()
    pdf = pdf[pdf["first_name_original"].isin(visible_names)] if visible_names else pdf.iloc[0:0]
    if pdf.empty:
        st.info("Aucune courbe visible. Cochez au moins un prenom.")
        st.stop()
    fig = px.line(pdf, x="year", y=measure, color="first_name_original", line_dash="geographic_code", markers=True, color_discrete_map=name_colors)
    fig.update_traces(connectgaps=False)
    fig.update_layout(yaxis_title=MEASURE_LABELS.get(measure, measure), xaxis_title="Annee", legend_title="Prenom")
    st.plotly_chart(fig, use_container_width=True)
    peaks = all_peaks(df)
    kpis = st.columns(3)
    kpis[0].metric("Pic en nombre", peaks["peak_count"]["value"] or "ND", ", ".join(map(str, peaks["peak_count"]["years"])) or "ND")
    kpis[1].metric("Pic en frequence", peaks["peak_frequency"]["value"] or "ND", ", ".join(map(str, peaks["peak_frequency"]["years"])) or "ND")
    kpis[2].metric("Meilleur rang", peaks["best_rank"]["value"] or "ND", ", ".join(map(str, peaks["best_rank"]["years"])) or "ND")
    readable_dataframe(df)
    with st.expander("Culture / origine / religion documentees"):
        st.caption("Information issue du catalogue local, separee des statistiques.")
        st.dataframe(
            [
                {
                    "prenom": row.get("first_name"),
                    "origine linguistique": row.get("language_origin", "Non documente"),
                    "culture": row.get("cultural_origin", "Non documente"),
                    "tradition religieuse": row.get("religious_tradition", "Non documente"),
                    "confiance": row.get("confidence", "ND"),
                }
                for row in lookup_many(names)
            ],
            use_container_width=True,
            hide_index=True,
        )
    with st.expander("Details techniques des pics"):
        st.json(peaks)
