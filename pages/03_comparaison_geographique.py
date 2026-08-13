from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.models import QueryFilters
from src.queries import available_geographic_codes, available_values, name_suggestions, query_prenoms
from src.ui import MEASURE_LABELS, color_map, colored_selection, config_actions, encode_query_list, hydrate_state_from_query, measure_select, names_csv_input, page_header, query_value, readable_dataframe, removable_names_control, set_bookmark_query, visible_names_control

page_header("Comparaison geographique")
st.markdown("Cette page ne fonctionne que si un dataset actif contient des codes geographiques. Le dataset INSEE national n'a pas de departements ni regions.")
territory_options = available_values("geographic_code", limit=500)
if not territory_options:
    st.warning("Aucun territoire disponible dans les datasets actifs. Importez le fichier INSEE regional ou departemental pour utiliser cette page.")
    st.stop()
name_options = name_suggestions(n=2500)
max_names = 12
measure_options = list(MEASURE_LABELS.keys())
url_names = query_value("names")
url_level = query_value("level", "departement")
url_measure = query_value("measure", "frequency_per_10000")
url_visible = query_value("visible")
url_territories = [value.strip() for value in query_value("territories").split(",") if value.strip()]
hydrate_state_from_query("geo_names_csv", url_names)
names, _ = names_csv_input("Prenoms separes par des virgules", name_options, default=["EMMA"], key="geo_names_csv", max_names=max_names, visible_key="geo_visible")
name_colors = color_map(names)
colored_selection(names, name_colors, "Prenoms dans le graphique")
removable_names_control(names, "geo_names_csv", name_colors, name_options, max_names=max_names, visible_key="geo_visible")
visible_names = visible_names_control(names, name_colors, url_visible, "geo_visible")
level_options = ["departement", "region"]
geographic_level = st.selectbox("Niveau", level_options, index=level_options.index(url_level) if url_level in level_options else 0, format_func=lambda x: {"region": "Regions", "departement": "Departements"}[x])
level_territories = available_geographic_codes(geographic_level, limit=500)
default_territories = [value for value in url_territories if value in level_territories][:6] or level_territories[:2]
territories = st.multiselect("Territoires (6 maximum)", level_territories, default=default_territories, max_selections=6, placeholder="Tapez un code departement ou region", filter_mode="fuzzy")
if len(territories) > 6:
    st.error("Limite de 6 territoires simultanes.")
    st.stop()
if not names:
    st.info("Saisissez au moins un prenom, par exemple: EMMA, GABRIEL")
    st.stop()
measure = measure_select(default=url_measure if url_measure in measure_options else "frequency_per_10000")
config = {
    "page": "comparaison_geographique",
    "names": names,
    "geographic_level": geographic_level,
    "territories": territories,
    "measure": measure,
    "visible_names": visible_names,
}
set_bookmark_query(
    {
        "names": ",".join(names),
        "visible": encode_query_list(visible_names),
        "level": geographic_level,
        "territories": ",".join(territories),
        "measure": measure,
    }
)
config_actions(config, "config_comparaison_geographique")
df = query_prenoms(QueryFilters(names=names, geographic_level=geographic_level, geographic_codes=territories, measure=measure, limit=10000))
if df.is_empty():
    st.info("Non disponible")
else:
    st.warning("Attention : les perimetres, populations de reference et methodes de publication peuvent varier.")
    pdf = df.to_pandas()
    pdf = pdf[pdf["first_name_original"].isin(visible_names)] if visible_names else pdf.iloc[0:0]
    if pdf.empty:
        st.info("Aucune courbe visible. Cochez au moins un prenom.")
        st.stop()
    pdf["serie"] = pdf["first_name_original"].astype(str) + " - " + pdf["geographic_code"].astype(str)
    fig = px.line(pdf, x="year", y=measure, color="first_name_original", line_dash="geographic_code", markers=True, color_discrete_map=name_colors)
    fig.update_layout(yaxis_title=MEASURE_LABELS.get(measure, measure), xaxis_title="Annee")
    st.plotly_chart(fig, use_container_width=True)
    readable_dataframe(df)
