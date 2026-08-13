from __future__ import annotations

from urllib.parse import quote_plus

from .config import load_yaml, save_yaml
from .normalizer import normalize_name


def entries() -> list[dict]:
    return load_yaml("name_dictionaries.yml", {}).get("names", [])


def lookup(first_name: str) -> dict:
    normalized = normalize_name(first_name)
    found = next((row for row in entries() if normalize_name(row.get("first_name", "")) == normalized), None)
    if found:
        return found
    return {
        "first_name": first_name,
        "status": "Origine non documentee dans le catalogue local",
        "links": external_links(first_name),
    }


def lookup_many(first_names: list[str]) -> list[dict]:
    return [lookup(name) for name in first_names]


def facets() -> dict[str, list[str]]:
    result = {"language_origin": set(), "cultural_origin": set(), "religious_tradition": set(), "confidence": set()}
    for row in entries():
        for key in result:
            raw = str(row.get(key) or "").strip()
            if not raw:
                continue
            for value in raw.replace("/", ";").split(";"):
                value = value.strip()
                if value:
                    result[key].add(value)
    return {key: sorted(values) for key, values in result.items()}


def search(
    text: str = "",
    language_origin: str | None = None,
    cultural_origin: str | None = None,
    religious_tradition: str | None = None,
    confidence: str | None = None,
) -> list[dict]:
    needle = normalize_name(text)
    rows = entries()
    if needle:
        rows = [
            row
            for row in rows
            if needle in normalize_name(" ".join([str(row.get("first_name", "")), str(row.get("meaning", "")), str(row.get("etymology", ""))]))
        ]
    filters = {
        "language_origin": language_origin,
        "cultural_origin": cultural_origin,
        "religious_tradition": religious_tradition,
        "confidence": confidence,
    }
    for key, value in filters.items():
        if value:
            rows = [row for row in rows if normalize_name(value) in normalize_name(str(row.get(key, "")))]
    return rows


def external_links(first_name: str) -> dict[str, str]:
    q = quote_plus(first_name)
    return {
        "Behind the Name": f"https://www.behindthename.com/name/{q}",
        "Wiktionnaire": f"https://fr.wiktionary.org/wiki/{q}",
        "Lexilogos": f"https://www.lexilogos.com/prenoms.htm?prenom={q}",
    }


def add_entry(entry: dict) -> None:
    data = load_yaml("name_dictionaries.yml", {})
    names = [row for row in data.get("names", []) if row.get("first_name", "").lower() != entry.get("first_name", "").lower()]
    names.append(entry)
    data["names"] = names
    save_yaml("name_dictionaries.yml", data)
