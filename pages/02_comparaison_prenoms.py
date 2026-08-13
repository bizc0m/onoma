from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.etymology import external_links, lookup_many
from src.models import QueryFilters
from src.queries import name_suggestions, popular_names, query_prenoms
from src.ui import MEASURE_LABELS, color_map, colored_selection, config_actions, encode_query_list, hydrate_state_from_query, names_csv_input, page_header, query_value, readable_dataframe, removable_names_control, set_bookmark_query, visible_names_control

page_header("Comparaison de prenoms")
st.markdown("Comparez jusqu'a 12 prenoms presents dans les datasets actifs. Les variantes accentuees restent separees par defaut.")
sex_options = ["", "F", "M"]
level_options = ["national", "region", "departement"]
measure_options = list(MEASURE_LABELS.keys())
max_names = 12
url_names = query_value("names")
url_sex = query_value("sex")
url_level = query_value("level", "national")
url_measure = query_value("measure", "frequency_per_10000")
url_variants = query_value("variants", "0")
url_visible = query_value("visible")
try:
    url_from = int(query_value("from", "2000"))
    url_to = int(query_value("to", "2025"))
except ValueError:
    url_from, url_to = 2000, 2025
url_from = max(1900, min(url_from, 2025))
url_to = max(1900, min(url_to, 2025))
if url_from > url_to:
    url_from, url_to = url_to, url_from
hydrate_state_from_query("compare_names_csv", url_names)
with st.container(border=True):
    st.markdown("**Requete**")
    filter_cols = st.columns([1, 1, 1, 2])
    sex = filter_cols[0].selectbox("Sexe", sex_options, index=sex_options.index(url_sex) if url_sex in sex_options else 0, format_func=lambda x: {"": "Tous", "F": "Filles", "M": "Garcons"}[x])
    geographic_level = filter_cols[1].selectbox("Niveau", level_options, index=level_options.index(url_level) if url_level in level_options else 0, format_func=lambda x: {"national": "France entiere", "region": "Regions", "departement": "Departements"}[x])
    measure = filter_cols[2].selectbox("Mesure", measure_options, index=measure_options.index(url_measure) if url_measure in measure_options else measure_options.index("frequency_per_10000"), format_func=lambda key: MEASURE_LABELS[key])
    group_variants = filter_cols[3].toggle("Variantes accent-insensible", value=url_variants in {"1", "true", "True", "yes"})

    year_start, year_end = st.slider("Periode", 1900, 2025, (url_from, url_to))
    suggestions = name_suggestions(sex=sex or None)
    top_2025 = popular_names(year=2025, sex=sex or None, n=20)
    default_names = [name for name in ["EMMA", "LOUISE", "JADE"] if name in suggestions] or top_2025[:3]
    names, _ = names_csv_input(
        "Prenoms separes par des virgules",
        suggestions,
        default=default_names[:3],
        key="compare_names_csv",
        max_names=max_names,
        visible_key="compare_visible",
    )
    name_colors = color_map(names)
    colored_selection(names, name_colors, "Prenoms selectionnes")
    removable_names_control(names, "compare_names_csv", name_colors, suggestions, max_names=max_names, visible_key="compare_visible")
    visible_names = visible_names_control(names, name_colors, url_visible, "compare_visible")

if not names:
    st.info("Saisissez au moins un prenom, par exemple: EMMA, LOUISE, GABRIEL")
    st.stop()
config = {
    "page": "comparaison_prenoms",
    "names": names,
    "sex": sex or None,
    "geographic_level": geographic_level,
    "year_start": year_start,
    "year_end": year_end,
    "measure": measure,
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
st.caption("URL bookmarkable: les filtres courants sont encodes dans l'adresse.")
config_actions(config, "config_comparaison_prenoms")
df = query_prenoms(QueryFilters(names=names, sex=sex or None, geographic_level=geographic_level, year_start=year_start, year_end=year_end, measure=measure, group_variants=group_variants, limit=10000))
if measure == "indexed_base_100" and not df.is_empty():
    from src.metrics import indexed_base_100
    df = indexed_base_100(df)
if df.is_empty():
    st.info("Non disponible")
else:
    if geographic_level != "national":
        st.caption("Niveau region/departement: le graphique affiche aussi une distinction par territoire. Pour comparer proprement des territoires, utilisez Geographie > Comparer des territoires.")
    pdf = df.to_pandas()
    pdf = pdf[pdf["first_name_original"].isin(visible_names)] if visible_names else pdf.iloc[0:0]
    if pdf.empty:
        st.info("Aucune courbe visible. Cochez au moins un prenom.")
        st.stop()
    fig = px.line(
        pdf,
        x="year",
        y=measure,
        color="first_name_original",
        line_dash="sex",
        markers=True,
        color_discrete_map=name_colors,
        custom_data=["first_name_original", "sex"],
    )
    fig.update_traces(
        connectgaps=False,
        hovertemplate="<b>%{customdata[0]} (%{customdata[1]})</b><br>%{y} · %{x}<extra></extra>",
    )
    fig.update_layout(yaxis_title=MEASURE_LABELS.get(measure, measure), xaxis_title="Annee")
    st.plotly_chart(fig, use_container_width=True)
    source_rows = (
        pdf[["source_name", "source_url"]]
        .dropna()
        .drop_duplicates()
        .sort_values(["source_name", "source_url"])
        .to_dict("records")
    )
    if source_rows:
        links = []
        for row in source_rows[:5]:
            label = row.get("source_name") or "Source"
            url = row.get("source_url")
            if url:
                links.append(f"[{label}]({url})")
        if links:
            st.markdown("Ressource: " + " · ".join(links))
    with st.expander("Culture / origine / religion documentees"):
        st.caption("Information issue du catalogue local, separee des statistiques.")
        culture_rows = [
                {
                    "prenom": row.get("first_name"),
                    "origine linguistique": row.get("language_origin", "Non documente"),
                    "culture": row.get("cultural_origin", "Non documente"),
                    "tradition religieuse": row.get("religious_tradition", "Non documente"),
                    "confiance": row.get("confidence", "ND"),
                    "sens / origine": row.get("dictionary_url") or external_links(row.get("first_name", ""))["Behind the Name"],
                    "wiktionnaire": external_links(row.get("first_name", ""))["Wiktionnaire"],
                }
                for row in lookup_many(names)
            ]
        st.dataframe(
            culture_rows,
            use_container_width=True,
            hide_index=True,
            column_config={
                "sens / origine": st.column_config.LinkColumn("sens / origine"),
                "wiktionnaire": st.column_config.LinkColumn("wiktionnaire"),
            },
        )
    readable_dataframe(df)
