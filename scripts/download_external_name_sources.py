from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

import requests
import yaml


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "external"
SEED_PATH = ROOT / "data" / "seeds" / "maghreb_names_v1.yml"
DICT_PATH = ROOT / "config" / "name_dictionaries.yml"
OUT_PATH = OUT_DIR / "wikidata_name_search.json"
MANIFEST_PATH = OUT_DIR / "external_sources_manifest.json"
API_URL = "https://www.wikidata.org/w/api.php"


def load_names() -> list[str]:
    names: list[str] = []
    if DICT_PATH.exists():
        data = yaml.safe_load(DICT_PATH.read_text(encoding="utf-8")) or {}
        names.extend(str(row.get("first_name", "")).strip() for row in data.get("names", []))
    if SEED_PATH.exists():
        data = yaml.safe_load(SEED_PATH.read_text(encoding="utf-8")) or {}
        names.extend(str(name).strip() for name in data.get("names", []))
    seen = set()
    result = []
    for name in names:
        key = name.casefold()
        if name and key not in seen:
            seen.add(key)
            result.append(name)
    return result


def external_links(name: str) -> dict[str, str]:
    q = quote_plus(name)
    return {
        "wiktionary_fr": f"https://fr.wiktionary.org/wiki/{q}",
        "behind_the_name": f"https://www.behindthename.com/name/{q}",
        "lexilogos": f"https://www.lexilogos.com/prenoms.htm?prenom={q}",
    }


def search_wikidata(name: str) -> list[dict]:
    params = {
        "action": "wbsearchentities",
        "format": "json",
        "language": "fr",
        "uselang": "fr",
        "type": "item",
        "limit": 5,
        "search": name,
        "origin": "*",
    }
    response = requests.get(API_URL, params=params, timeout=20, headers={"User-Agent": "onoma/0.1 local research"})
    response.raise_for_status()
    payload = response.json()
    rows = []
    for item in payload.get("search", []):
        rows.append(
            {
                "id": item.get("id"),
                "label": item.get("label"),
                "description": item.get("description"),
                "concepturi": item.get("concepturi"),
                "repository": item.get("repository"),
                "url": item.get("url") or f"https://www.wikidata.org/wiki/{item.get('id')}",
                "match": item.get("match"),
            }
        )
    return rows


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    names = load_names()
    cache = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "Wikidata wbsearchentities",
        "api_url": API_URL,
        "license": "CC0",
        "note": "Recherche documentaire. Les resultats doivent etre verifies avant assertion forte.",
        "names": {},
    }
    for index, name in enumerate(names, start=1):
        try:
            cache["names"][name] = {
                "wikidata_results": search_wikidata(name),
                "external_links": external_links(name),
            }
        except Exception as exc:  # noqa: BLE001
            cache["names"][name] = {
                "error": str(exc),
                "external_links": external_links(name),
            }
        print(f"{index}/{len(names)} {name}")
        time.sleep(0.2)
    OUT_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    MANIFEST_PATH.write_text(
        json.dumps(
            {
                "generated_at": cache["generated_at"],
                "sources": [
                    {
                        "name": "Wikidata",
                        "url": "https://www.wikidata.org/wiki/Wikidata:Data_access",
                        "api_url": API_URL,
                        "license": "CC0",
                    },
                    {
                        "name": "Wiktionnaire FR",
                        "url": "https://fr.wiktionary.org/",
                    },
                    {
                        "name": "Behind the Name",
                        "url": "https://www.behindthename.com/",
                    },
                    {
                        "name": "Lexilogos prenoms",
                        "url": "https://www.lexilogos.com/prenoms.htm",
                    },
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(OUT_PATH)


if __name__ == "__main__":
    main()
