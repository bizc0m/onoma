from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import CONFIG_DIR, ROOT
from .etymology import entries, external_links
from .normalizer import normalize_name

ONTOLOGY_PATH = CONFIG_DIR / "name_ontology.yml"
EXTERNAL_CACHE_PATH = ROOT / "data" / "external" / "wikidata_name_search.json"
SEED_PATH = ROOT / "data" / "seeds" / "maghreb_names_v1.yml"


def load_ontology() -> dict[str, Any]:
    import yaml

    if not ONTOLOGY_PATH.exists():
        return {}
    return yaml.safe_load(ONTOLOGY_PATH.read_text(encoding="utf-8")) or {}


def load_external_cache() -> dict[str, Any]:
    if not EXTERNAL_CACHE_PATH.exists():
        return {"names": {}}
    return json.loads(EXTERNAL_CACHE_PATH.read_text(encoding="utf-8"))


def seed_names() -> list[str]:
    import yaml

    if not SEED_PATH.exists():
        return []
    data = yaml.safe_load(SEED_PATH.read_text(encoding="utf-8")) or {}
    return [str(name) for name in data.get("names", []) if str(name).strip()]


def all_documentary_names() -> list[str]:
    values = [row.get("first_name", "") for row in entries()] + seed_names()
    seen = set()
    result = []
    for value in values:
        name = str(value).strip()
        key = normalize_name(name)
        if name and key not in seen:
            seen.add(key)
            result.append(name)
    return result


def _terms_for_dimension(dimension: str) -> dict[str, dict]:
    ontology = load_ontology()
    return ontology.get("dimensions", {}).get(dimension, {}).get("nodes", {})


def match_terms(text: str, dimension: str) -> list[str]:
    haystack = normalize_name(text)
    matches: list[str] = []
    for node_id, node in _terms_for_dimension(dimension).items():
        labels = [node.get("label", ""), node_id] + list(node.get("aliases", []) or [])
        if any(normalize_name(label) and normalize_name(label) in haystack for label in labels):
            matches.append(node_id)
    return sorted(set(matches))


def external_record(name: str) -> dict[str, Any]:
    cache = load_external_cache().get("names", {})
    normalized = normalize_name(name)
    for cached_name, record in cache.items():
        if normalize_name(cached_name) == normalized:
            return record
    return {"external_links": external_links(name)}


def entry_for_name(name: str) -> dict[str, Any]:
    normalized = normalize_name(name)
    found = next((row for row in entries() if normalize_name(row.get("first_name", "")) == normalized), None)
    if found:
        return dict(found)
    record = external_record(name)
    first_result = (record.get("wikidata_results") or [{}])[0]
    return {
        "first_name": name,
        "language_origin": "",
        "cultural_origin": "",
        "religious_tradition": "",
        "meaning": first_result.get("description", ""),
        "variants": [],
        "related_names": [],
        "dictionary_url": first_result.get("url") or external_links(name)["Behind the Name"],
        "etymology_source": "Wikidata search / liens externes",
        "confidence": "piste a verifier",
        "notes": "Seed documentaire non integre comme origine attestee.",
    }


def annotate_name(name: str) -> dict[str, Any]:
    entry = entry_for_name(name)
    record = external_record(name)
    text = " ".join(
        str(entry.get(key, ""))
        for key in ["language_origin", "cultural_origin", "religious_tradition", "meaning", "etymology", "notes"]
    )
    wikidata_text = " ".join(
        " ".join(str(result.get(key, "")) for key in ["label", "description"])
        for result in record.get("wikidata_results", [])[:3]
    )
    combined = f"{text} {wikidata_text}"
    return {
        "first_name": entry.get("first_name", name),
        "language_origin": match_terms(combined, "language_origin"),
        "cultural_area": match_terms(combined, "cultural_area"),
        "people_or_usage_group": match_terms(combined, "people_or_usage_group"),
        "religious_tradition": match_terms(combined, "religious_tradition"),
        "historical_period": match_terms(combined, "historical_period"),
        "meaning": entry.get("meaning", ""),
        "confidence": entry.get("confidence", "piste a verifier"),
        "source": entry.get("dictionary_url") or entry.get("etymology_source") or external_links(name)["Behind the Name"],
        "external_links": record.get("external_links") or external_links(name),
        "wikidata_results": record.get("wikidata_results", []),
        "variants": entry.get("variants") or [],
        "related_names": entry.get("related_names") or [],
    }


def ontology_rows() -> list[dict[str, str]]:
    ontology = load_ontology()
    rows: list[dict[str, str]] = []
    for dimension_id, dimension in ontology.get("dimensions", {}).items():
        for node_id, node in dimension.get("nodes", {}).items():
            rows.append(
                {
                    "dimension": dimension.get("label", dimension_id),
                    "id": node_id,
                    "label": node.get("label", node_id),
                    "alias": ", ".join(node.get("aliases", []) or []),
                }
            )
    return rows


def association_candidates(names: list[str] | None = None, limit: int = 80) -> list[dict[str, Any]]:
    selected = names or all_documentary_names()
    annotated = [annotate_name(name) for name in selected]
    weights = load_ontology().get("association_weights", {})
    rows: list[dict[str, Any]] = []
    for index, left in enumerate(annotated):
        for right in annotated[index + 1 :]:
            score = 0
            reasons = []
            for field, weight_key, label in [
                ("language_origin", "same_language_origin", "origine linguistique"),
                ("cultural_area", "same_cultural_area", "aire culturelle"),
                ("people_or_usage_group", "same_usage_group", "groupe d'usage"),
                ("religious_tradition", "same_religious_tradition", "tradition documentaire"),
            ]:
                shared = sorted(set(left[field]) & set(right[field]))
                if shared:
                    score += int(weights.get(weight_key, 1)) * len(shared)
                    reasons.append(f"{label}: {', '.join(shared)}")
            if normalize_name(right["first_name"]) in [normalize_name(v) for v in left.get("variants", [])]:
                score += int(weights.get("explicit_variant", 5))
                reasons.append("variante explicite")
            if normalize_name(right["first_name"]) in [normalize_name(v) for v in left.get("related_names", [])]:
                score += int(weights.get("explicit_related_name", 4))
                reasons.append("prenom relie explicitement")
            if score > 0:
                rows.append(
                    {
                        "prenom A": left["first_name"],
                        "prenom B": right["first_name"],
                        "score": score,
                        "raisons": " ; ".join(reasons),
                    }
                )
    return sorted(rows, key=lambda row: (-row["score"], row["prenom A"], row["prenom B"]))[:limit]


def annotated_rows(names: list[str] | None = None) -> list[dict[str, Any]]:
    return [
        {
            "prenom": row["first_name"],
            "origine linguistique": ", ".join(row["language_origin"]) or "ND",
            "aire culturelle": ", ".join(row["cultural_area"]) or "ND",
            "groupe usage / peuple documentaire": ", ".join(row["people_or_usage_group"]) or "ND",
            "tradition": ", ".join(row["religious_tradition"]) or "ND",
            "periode": ", ".join(row["historical_period"]) or "ND",
            "sens": row.get("meaning") or "ND",
            "confiance": row.get("confidence") or "ND",
            "source": row.get("source") or "ND",
        }
        for row in [annotate_name(name) for name in (names or all_documentary_names())]
    ]
