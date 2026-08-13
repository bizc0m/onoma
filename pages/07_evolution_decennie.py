from __future__ import annotations

import plotly.express as px
import polars as pl
import streamlit as st

from src.models import QueryFilters
from src.queries import name_suggestions, query_prenoms
from src.ui import MEASURE_LABELS, color_map, colored_selection, config_actions, encode_query_list, hydrate_state_from_query, measure_select, names_csv_input, page_header, query_value, readable_dataframe, removable_names_control, set_bookmark_query, visible_names_control

page_header("Evolution par decennie")
sex_options = ["", "F", "M"]
level_options = ["national", "region", "departement"]
measure_options = list(MEASURE_LABELS.keys())
url_names = query_value("names")
url_sex = query_value("sex")
url_level = query_value("level", "national")
url_measure = query_value("measure", "count")
url_visible = query_value("visible")
max_names = 12
hydrate_state_from_query("decade_names_csv", url_names)
sex = st.selectbox("Sexe", sex_options, index=sex_options.index(url_sex) if url_sex in sex_options else 0, format_func=lambda x: {"": "Tous", "F": "Filles", "M": "Garcons"}[x])
geographic_level = st.selectbox("Niveau", level_options, index=level_options.index(url_level) if url_level in level_options else 0, format_func=lambda x: {"national": "France entiere", "region": "Regions", "departement": "Departements"}[x])
measure = measure_select(default=url_measure if url_measure in measure_options else "count")
suggestions = name_suggestions(sex=sex or None)
names, _ = names_csv_input("Prenoms separes par des virgules", suggestions, default=["EMMA", "LOUISE"], key="decade_names_csv", max_names=max_names, visible_key="decade_visible")
name_colors = color_map(names)
colored_selection(names, name_colors, "Prenoms dans le graphique")
removable_names_control(names, "decade_names_csv", name_colors, suggestions, max_names=max_names, visible_key="decade_visible")
visible_names = visible_names_control(names, name_colors, url_visible, "decade_visible")
config = {
    "page": "evolution_decennie",
    "names": names,
    "sex": sex or None,
    "geographic_level": geographic_level,
    "measure": measure,
    "visible_names": visible_names,
}
set_bookmark_query(
    {
        "names": ",".join(names),
        "visible": encode_query_list(visible_names),
        "sex": sex,
        "level": geographic_level,
        "measure": measure,
    }
)
config_actions(config, "config_evolution_decennie")
if not names:
    st.info("Saisissez au moins un prenom, par exemple: EMMA, LOUISE")
    st.stop()
raw = query_prenoms(QueryFilters(names=names, sex=sex or None, geographic_level=geographic_level, measure=measure, limit=100000))
df = (
    raw.with_columns(((pl.col("year") // 10) * 10).alias("decade"))
    .group_by(["decade", "first_name_original"])
    .agg(pl.col(measure).sum().alias("value"))
    .sort(["decade", "first_name_original"])
    if not raw.is_empty()
    else raw
)
if df.is_empty():
    st.info("Non disponible")
else:
    pdf = df.to_pandas()
    pdf = pdf[pdf["first_name_original"].isin(visible_names)] if visible_names else pdf.iloc[0:0]
    if pdf.empty:
        st.info("Aucune barre visible. Cochez au moins un prenom.")
        st.stop()
    fig = px.bar(pdf, x="decade", y="value", color="first_name_original", barmode="group", color_discrete_map=name_colors)
    fig.update_layout(yaxis_title=MEASURE_LABELS.get(measure, measure), xaxis_title="Decennie")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(df, use_container_width=True, hide_index=True)
    with st.expander("Donnees source filtrees"):
        readable_dataframe(raw)
