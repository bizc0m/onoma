from __future__ import annotations

import json
from datetime import datetime

import plotly.express as px
import streamlit as st

from .config import SAVED_VIEWS_DIR
from .normalizer import normalize_name
from .queries import dataset_summary

METHODOLOGY = (
    "Ces donnees concernent les prenoms attribues aux nouveau-nes, et non le nombre de personnes "
    "actuellement vivantes portant ce prenom. Les periodes, seuils de confidentialite, arrondis et "
    "definitions varient selon les pays et les sources."
)

MEASURE_LABELS = {
    "count": "Nombre de naissances",
    "percentage": "Pourcentage",
    "frequency_per_10000": "Frequence pour 10 000",
    "rank": "Rang",
    "indexed_base_100": "Indice base 100",
}

DISPLAY_COLUMNS = [
    "country_code",
    "year",
    "first_name_original",
    "sex",
    "count",
    "frequency_per_10000",
    "rank",
    "geographic_level",
    "geographic_code",
    "suppressed",
    "source_name",
]

SERIES_COLORS = px.colors.qualitative.Safe + px.colors.qualitative.Dark24 + px.colors.qualitative.Set2


def page_header(title: str) -> None:
    st.set_page_config(page_title="Onoma", layout="wide")
    st.sidebar.title("Onoma")
    st.sidebar.caption("Anthroponym - cultures, histoires, sources citees.")
    st.sidebar.markdown("[Accueil](/)")
    st.sidebar.markdown("**Explorer**")
    st.sidebar.markdown("[Un prenom](/exploration_prenom)")
    st.sidebar.markdown("[Comparer des prenoms](/comparaison_prenoms)")
    st.sidebar.markdown("[Par decennie](/evolution_decennie)")
    st.sidebar.markdown("**Geographie**")
    st.sidebar.markdown("[Comparer des territoires](/comparaison_geographique)")
    st.sidebar.markdown("[Carte](/carte)")
    st.sidebar.markdown("[Pays et blocs](/pays_et_blocs)")
    st.sidebar.markdown("**Donnees**")
    st.sidebar.markdown("[Datasets et sources](/datasets_importes)")
    st.sidebar.markdown("[Qualite](/qualite_donnees)")
    st.sidebar.markdown("[Catalogue sources](/sources_europeennes)")
    st.sidebar.markdown("**Outils**")
    st.sidebar.markdown("[Requete avancee](/constructeur_requetes)")
    st.sidebar.markdown("[Vues sauvegardees](/vues_sauvegardees)")
    st.sidebar.markdown("[Culture, origine, religion](/origine_prenom)")
    st.sidebar.markdown("[Ontologie prenoms](/ontologie_prenoms)")
    st.sidebar.markdown("[Parametres](/parametres)")
    st.title(title)
    summary = dataset_summary()
    cols = st.columns(6)
    cols[0].metric("Lignes", summary["rows"])
    cols[1].metric("Datasets actifs", summary["datasets"])
    cols[2].metric("Pays", summary["countries"])
    cols[3].metric("Territoires", summary["territories"])
    cols[4].metric("Debut", summary["min_year"] or "ND")
    cols[5].metric("Fin", summary["max_year"] or "ND")
    st.info(METHODOLOGY)


def help_panel(title: str, body: str) -> None:
    st.markdown(f"**{title}**")
    st.caption(body)


def readable_dataframe(df, limit: int = 500) -> None:
    if df.is_empty():
        st.info("Non disponible pour la selection courante.")
        return
    columns = [column for column in DISPLAY_COLUMNS if column in df.columns]
    st.dataframe(df.select(columns).head(limit), use_container_width=True, hide_index=True)


def color_map(values: list[str]) -> dict[str, str]:
    return {value: SERIES_COLORS[index % len(SERIES_COLORS)] for index, value in enumerate(values)}


def colored_selection(values: list[str], colors: dict[str, str], label: str = "Selection") -> None:
    if not values:
        st.caption(f"{label}: aucune valeur")
        return
    chips = []
    for value in values:
        color = colors.get(value, "#4C78A8")
        chips.append(
            f"<span style='display:inline-flex;align-items:center;gap:6px;"
            f"border:1px solid {color};border-left:10px solid {color};"
            f"border-radius:6px;padding:4px 8px;margin:2px 4px 2px 0;"
            f"font-size:0.9rem;background:rgba(255,255,255,0.04);'>{value}</span>"
        )
    st.markdown(f"**{label}**<br>" + "".join(chips), unsafe_allow_html=True)


def query_list(value: str) -> list[str]:
    if value == "__none__":
        return []
    return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]


def encode_query_list(values: list[str]) -> str:
    return ",".join(values) if values else "__none__"


def _visible_checkbox_key(visible_key: str, value: str) -> str:
    return f"{visible_key}_{normalize_name(value)}"


def visible_names_control(values: list[str], colors: dict[str, str], url_value: str, key: str) -> list[str]:
    if not values:
        return []
    default_visible = query_list(url_value) if url_value else values
    default_visible = [value for value in values if value in default_visible]
    url_marker_key = f"{key}_url_value"
    seen_key = f"{key}_seen_values"
    previous_values = set(st.session_state.get(seen_key, []))
    if st.session_state.get(url_marker_key) != url_value:
        for value in values:
            st.session_state[_visible_checkbox_key(key, value)] = value in default_visible
        st.session_state[url_marker_key] = url_value
    else:
        for value in values:
            value_key = _visible_checkbox_key(key, value)
            if value not in previous_values and value_key not in st.session_state:
                st.session_state[value_key] = True
    st.session_state[seen_key] = values

    st.markdown("**Visibilite du graphique**")
    cols = st.columns(min(6, max(1, len(values))))
    visible: list[str] = []
    for index, value in enumerate(values):
        check_key = _visible_checkbox_key(key, value)
        color = colors.get(value, "#4C78A8")
        with cols[index % len(cols)]:
            if st.checkbox(value, key=check_key):
                visible.append(value)
            st.markdown(
                f"<div style='height:4px;background:{color};border-radius:2px;margin-top:-8px;margin-bottom:8px;'></div>",
                unsafe_allow_html=True,
            )
    if not visible:
        st.warning("Aucun prenom visible dans le graphique.")
    return visible


def removable_names_control(values: list[str], target_key: str, colors: dict[str, str], options: list[str], max_names: int = 6, visible_key: str | None = None) -> None:
    if not values:
        return
    st.markdown("**Retirer un prenom**")
    cols = st.columns(min(6, max(1, len(values))))
    for index, value in enumerate(values):
        color = colors.get(value, "#4C78A8")
        with cols[index % len(cols)]:
            st.button(
                f"Retirer {value}",
                key=f"remove_{target_key}_{normalize_name(value)}",
                on_click=_remove_suggestion,
                args=(target_key, value, options, max_names, visible_key),
                use_container_width=True,
            )
            st.markdown(
                f"<div style='height:4px;background:{color};border-radius:2px;margin-top:-6px;margin-bottom:8px;'></div>",
                unsafe_allow_html=True,
            )


def config_actions(config: dict, prefix: str) -> None:
    payload = json.dumps(config, ensure_ascii=False, indent=2)
    cols = st.columns([1, 1, 4])
    cols[0].download_button("Telecharger config JSON", payload, f"{prefix}.json", "application/json")
    if cols[1].button("Sauvegarder config", key=f"save_{prefix}"):
        SAVED_VIEWS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = SAVED_VIEWS_DIR / f"{prefix}_{stamp}.json"
        path.write_text(payload, encoding="utf-8")
        st.success(f"Config sauvegardee: {path.name}")


def query_value(name: str, default: str = "") -> str:
    value = st.query_params.get(name, default)
    if isinstance(value, list):
        return str(value[-1]) if value else default
    return str(value) if value is not None else default


def hydrate_state_from_query(key: str, value: str) -> None:
    if not value:
        return
    marker_key = f"{key}_query_value"
    if st.session_state.get(marker_key) == value:
        return
    st.session_state[key] = value
    st.session_state[marker_key] = value


def set_bookmark_query(params: dict[str, object]) -> None:
    desired = {key: str(value) for key, value in params.items() if value not in (None, "", [])}
    current = {key: query_value(key) for key in desired}
    stale_keys = [key for key in st.query_params.keys() if key not in desired]
    if current == desired and not stale_keys:
        return
    st.query_params.clear()
    for key, value in desired.items():
        st.query_params[key] = value


def measure_select(label: str = "Mesure", default: str = "count") -> str:
    options = list(MEASURE_LABELS.keys())
    index = options.index(default) if default in options else 0
    selected = st.selectbox(label, options, index=index, format_func=lambda key: MEASURE_LABELS[key])
    return selected


def name_select(label: str, options: list[str], default: str | None = None, key: str | None = None) -> str:
    if not options:
        return st.text_input(label, value=default or "", key=key)
    default_value = default if default in options else options[0]
    index = options.index(default_value)
    return st.selectbox(
        label,
        options,
        index=index,
        placeholder="Tapez pour chercher un prenom",
        accept_new_options=True,
        filter_mode="fuzzy",
        key=key,
    )


def names_multiselect(label: str, options: list[str], default: list[str] | None = None, key: str | None = None) -> list[str]:
    default = [name for name in (default or []) if name in options] or options[: min(3, len(options))]
    selected = st.multiselect(
        label,
        options,
        default=default,
        max_selections=6,
        placeholder="Tapez pour chercher, maximum 6",
        accept_new_options=True,
        filter_mode="fuzzy",
        key=key,
    )
    by_normalized = {normalize_name(option): option for option in options}
    cleaned: list[str] = []
    for value in selected:
        canonical = by_normalized.get(normalize_name(value), str(value).upper())
        if canonical not in cleaned:
            cleaned.append(canonical)
    return cleaned


def parse_names_csv(raw: str, options: list[str] | None = None, max_names: int = 6) -> tuple[list[str], list[str]]:
    options = options or []
    by_normalized = {normalize_name(option): option for option in options}
    names: list[str] = []
    unknown: list[str] = []
    for part in raw.replace(";", ",").split(","):
        value = part.strip()
        if not value:
            continue
        canonical = by_normalized.get(normalize_name(value), value.upper())
        if canonical not in names:
            names.append(canonical)
        if options and normalize_name(value) not in by_normalized:
            unknown.append(canonical)
        if len(names) >= max_names:
            break
    return names, unknown


def names_csv_input(
    label: str,
    options: list[str],
    default: list[str] | None = None,
    key: str | None = None,
    help_text: str | None = None,
    max_names: int = 6,
    visible_key: str | None = None,
) -> tuple[list[str], list[str]]:
    default = default or []
    raw_default = ", ".join(default)
    key = key or f"{label}_csv"
    st.session_state.setdefault(key, raw_default)
    search_key = f"{key}_search"
    query = st.text_input(
        "Chercher un prenom a ajouter",
        key=search_key,
        placeholder="Tapez au moins 2 lettres, ex: gab, mar, lou",
        help="Tapez quelques lettres, choisissez un resultat, puis cliquez sur Ajouter.",
    )
    _search_result_select(query, options, target_key=key, key_prefix=f"{key}_match", max_names=max_names, visible_key=visible_key, search_key=search_key)
    raw = st.text_input(
        label,
        key=key,
        placeholder="Ex: EMMA, LOUISE, GABRIEL",
        help=help_text or f"Ajoutez/supprimez librement. Separez les prenoms par des virgules. Maximum {max_names}.",
    )
    names, unknown = parse_names_csv(raw, options, max_names=max_names)
    if len([part for part in raw.replace(";", ",").split(",") if part.strip()]) > max_names:
        st.warning(f"Seuls les {max_names} premiers prenoms sont pris en compte.")
    if unknown:
        st.caption("Prenoms non trouves dans les suggestions, conserves comme saisie libre: " + ", ".join(unknown))
    return names, unknown


def _search_result_select(query: str, options: list[str], target_key: str, key_prefix: str, limit: int = 30, max_names: int = 6, visible_key: str | None = None, search_key: str | None = None) -> None:
    query = query.strip()
    if len(query) < 2:
        st.caption("Autocomplete: tapez 2 lettres pour afficher les prenoms correspondants.")
        return
    normalized_query = normalize_name(query)
    prefix_matches = [option for option in options if normalize_name(option).startswith(normalized_query)]
    contains_matches = [option for option in options if normalized_query in normalize_name(option) and option not in prefix_matches]
    matches = (prefix_matches + contains_matches)[:limit]
    if not matches:
        st.caption("Aucune suggestion. Vous pouvez quand meme saisir le prenom dans le champ a virgules.")
        return
    selected = st.selectbox(
        f"{len(matches)} suggestion(s)",
        matches,
        key=f"{key_prefix}_select",
        placeholder="Choisissez un prenom",
    )
    st.button(
        f"Ajouter {selected}",
        key=f"{key_prefix}_add",
        on_click=_append_suggestion,
        args=(target_key, selected, options, max_names, visible_key, search_key),
    )


def _append_autocomplete(target_key: str, autocomplete_key: str, options: list[str]) -> None:
    option = st.session_state.get(autocomplete_key)
    if not option:
        return
    by_normalized = {normalize_name(value): value for value in options}
    canonical = by_normalized.get(normalize_name(option), str(option).upper())
    current = st.session_state.get(target_key, "")
    names, _ = parse_names_csv(current, options, max_names=6)
    if canonical not in names and len(names) < 6:
        names.append(canonical)
    st.session_state[target_key] = ", ".join(names)
    st.session_state[autocomplete_key] = ""


def suggestion_buttons(options: list[str], key_prefix: str, target_key: str, limit: int = 18) -> None:
    if not options:
        return
    st.caption("Suggestions rapides")
    cols = st.columns(6)
    for index, option in enumerate(options[:limit]):
        cols[index % 6].button(
            option,
            key=f"{key_prefix}_{index}_{option}",
            on_click=_append_suggestion,
            args=(target_key, option, options),
        )


def _append_suggestion(target_key: str, option: str, options: list[str], max_names: int = 6, visible_key: str | None = None, search_key: str | None = None) -> None:
    current = st.session_state.get(target_key, "")
    names, _ = parse_names_csv(current, options, max_names=max_names)
    if option not in names and len(names) < max_names:
        names.append(option)
    st.session_state[target_key] = ", ".join(names)
    if visible_key:
        st.session_state[_visible_checkbox_key(visible_key, option)] = True
    if search_key:
        st.session_state[search_key] = ""


def _remove_suggestion(target_key: str, option: str, options: list[str], max_names: int = 6, visible_key: str | None = None) -> None:
    current = st.session_state.get(target_key, "")
    names, _ = parse_names_csv(current, options, max_names=max_names)
    names = [name for name in names if normalize_name(name) != normalize_name(option)]
    st.session_state[target_key] = ", ".join(names)
    if visible_key:
        st.session_state[_visible_checkbox_key(visible_key, option)] = False


def status_badge(label: str) -> None:
    st.caption(f"Statut: {label}")


def empty_state() -> None:
    st.warning("Aucun dataset actif. Importez un fichier depuis la page Datasets importes ou lancez le mode demo explicitement etiquete.")
