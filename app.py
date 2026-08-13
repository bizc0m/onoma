from __future__ import annotations

import streamlit as st

from src.queries import dataset_summary, query_prenoms
from src.models import QueryFilters
from src.registry import DatasetRegistry
from src.ui import empty_state, page_header, readable_dataframe

page_header("Onoma")
summary = dataset_summary()

if summary["rows"] == 0:
    empty_state()
    st.markdown(
        """
        **Demarrage hors ligne.** Aucun telechargement automatique n'est effectue.

        1. Deposez vos fichiers dans `data/raw/{country_code}/{dataset_id}/` ou utilisez la page **Datasets importes**.
        2. Confirmez les metadonnees et le mapping de colonnes.
        3. Validez, normalisez, puis interrogez les Parquet avec DuckDB.

        Le mode demo est disponible via `python scripts/make_demo_data.py` et affiche uniquement des donnees synthetiques.
        """
    )
else:
    st.subheader("Etat du projet")
    st.success("Des datasets sont charges. Vous pouvez explorer, comparer ou exporter.")

    actions = st.columns(4)
    actions[0].page_link("pages/01_exploration_prenom.py", label="Explorer un prenom")
    actions[1].page_link("pages/02_comparaison_prenoms.py", label="Comparer des prenoms")
    actions[2].page_link("pages/04_pays_et_blocs.py", label="Pays et blocs")
    actions[3].page_link("pages/10_datasets_importes.py", label="Gerer les datasets")

    st.subheader("Datasets actifs")
    registry_rows = DatasetRegistry().active()
    if registry_rows:
        st.dataframe(
            [
                {
                    "dataset": row["dataset_id"],
                    "pays": row["country_name"],
                    "niveau": row["geographic_level"],
                    "periode": f"{row.get('period_start') or 'ND'}-{row.get('period_end') or 'ND'}",
                    "lignes": row.get("row_count", 0),
                    "statut": row.get("status"),
                    "source": row.get("source_url", ""),
                    "note": row.get("validation_summary", ""),
                }
                for row in registry_rows
            ],
            use_container_width=True,
            hide_index=True,
        )

    st.subheader("Apercu lisible des donnees")
    st.caption("Ce tableau est volontairement limite. Les exports contiennent les donnees completes filtrees.")
    df = query_prenoms(QueryFilters(limit=200))
    readable_dataframe(df)

    with st.expander("Voir le schema technique complet"):
        st.dataframe(df, use_container_width=True, hide_index=True)
