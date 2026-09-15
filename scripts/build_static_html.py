from __future__ import annotations

import html
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from collections import defaultdict

import polars as pl
import yaml


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "normalized" / "fr_insee_national_1900_2025.parquet"
DICTIONARY_PATH = ROOT / "config" / "name_dictionaries.yml"
SOURCES_PATH = ROOT / "config" / "sources.yml"
OUT_PATH = ROOT / "outputs" / "onoma.html"
STANDALONE_PATH = ROOT / "outputs" / "onoma-standalone.html"
APP_VERSION = "1.7.0"


def normalize_name(value: object) -> str:
    text = "" if value is None else str(value)
    text = text.strip().replace("’", "'").replace("`", "'")
    text = re.sub(r"[\s\-]+", " ", text)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text.lower()).strip()


def build_variant_groups(names: list[str]) -> dict[str, list[str]]:
    by_normalized: dict[str, list[str]] = defaultdict(list)
    for name in names:
        by_normalized[normalize_name(name)].append(name)
    groups: dict[str, list[str]] = {}
    if not DICTIONARY_PATH.exists():
        return groups

    data = yaml.safe_load(DICTIONARY_PATH.read_text(encoding="utf-8")) or {}
    for entry in data.get("names", []):
        base_matches = by_normalized.get(normalize_name(entry.get("first_name", "")), [])
        if not base_matches:
            continue
        canonical = sorted(base_matches, key=lambda name: (not name.isascii(), name))[0]
        aliases = [canonical]
        for match in base_matches:
            if match not in aliases:
                aliases.append(match)
        for value in entry.get("variants", []) or []:
            for match in by_normalized.get(normalize_name(value), []):
                if match not in aliases:
                    aliases.append(match)
        if len(aliases) > 1:
            groups[canonical] = aliases
    return groups


def load_dictionary_entries(names: list[str]) -> dict[str, dict[str, str]]:
    by_normalized: dict[str, list[str]] = defaultdict(list)
    for name in names:
        by_normalized[normalize_name(name)].append(name)
    entries: dict[str, dict[str, str]] = {}
    if not DICTIONARY_PATH.exists():
        return entries

    data = yaml.safe_load(DICTIONARY_PATH.read_text(encoding="utf-8")) or {}
    for entry in data.get("names", []):
        base_matches = by_normalized.get(normalize_name(entry.get("first_name", "")), [])
        if not base_matches:
            continue
        meta = {
            "culture": str(entry.get("cultural_origin") or ""),
            "origin": str(entry.get("language_origin") or ""),
            "meaning": str(entry.get("meaning") or ""),
            "url": str(entry.get("dictionary_url") or ""),
            "root_url": str(entry.get("root_url") or ""),
            "source": str(entry.get("etymology_source") or ""),
            "variant_urls": {
                normalize_name(key): str(value)
                for key, value in (entry.get("variant_urls") or {}).items()
            },
        }
        for match in base_matches:
            entries[match] = meta
        for value in entry.get("variants", []) or []:
            for match in by_normalized.get(normalize_name(value), []):
                entries[match] = meta
    return entries


def load_source_catalog() -> list[dict[str, str]]:
    if not SOURCES_PATH.exists():
        return []
    data = yaml.safe_load(SOURCES_PATH.read_text(encoding="utf-8")) or {}
    rows = []
    for source in data.get("sources", []):
        rows.append({str(key): "" if value is None else str(value) for key, value in source.items()})
    return rows


def build_payload() -> dict:
    df = (
        pl.scan_parquet(DATA_PATH)
        .filter((pl.col("geographic_level") == "national") & pl.col("count").is_not_null())
        .select(
            "first_name_original",
            "sex",
            "year",
            "count",
            "rank",
            "frequency_per_10000",
        )
        .sort(["first_name_original", "sex", "year"])
        .collect()
    )
    year_counts = df.group_by("year").agg(pl.col("count").sum().alias("count")).sort("year")
    top_2025 = (
        df.filter(pl.col("year") == 2025)
        .group_by("first_name_original")
        .agg(pl.col("count").sum().alias("count"))
        .sort(["count", "first_name_original"], descending=[True, False])
        .head(20)
    )
    names = df.get_column("first_name_original").unique().sort().to_list()
    name_index = {name: index for index, name in enumerate(names)}
    sex_index = {"F": 0, "M": 1, "U": 2}
    rows = []
    for row in df.iter_rows(named=True):
        rows.append(
            [
                name_index[row["first_name_original"]],
                sex_index.get(row["sex"], 2),
                int(row["year"]) - 1900,
                int(row["count"]),
                int(row["rank"] or 0),
                int(round(float(row["frequency_per_10000"] or 0) * 100)),
            ]
        )
    totals = (
        df.group_by("first_name_original")
        .agg(
            pl.col("count").sum().alias("total_count"),
            pl.when(pl.col("year") >= 2021)
            .then(pl.col("count"))
            .otherwise(0)
            .sum()
            .alias("recent_count"),
            pl.when((pl.col("year") >= 2016) & (pl.col("year") <= 2020))
            .then(pl.col("count"))
            .otherwise(0)
            .sum()
            .alias("previous_count"),
        )
    )
    stats_by_name = {
        row["first_name_original"]: [
            int(row["total_count"] or 0),
            int(row["recent_count"] or 0),
            int((row["recent_count"] or 0) - (row["previous_count"] or 0)),
        ]
        for row in totals.iter_rows(named=True)
    }
    return {
        "meta": {
            "title": "Onoma",
            "app_version": APP_VERSION,
            "slogan": "Anthroponym - Explore les prenoms personnels, leurs cultures et leurs histoires.",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "country": "France",
            "level": "national",
            "period": "1900-2025",
            "row_count": len(rows),
            "name_count": len(names),
            "source_name": "INSEE - Fichier des prenoms 2025",
            "source_page": "https://www.insee.fr/fr/statistiques/8595130?sommaire=8595113",
            "download_url": "https://www.insee.fr/fr/statistiques/fichier/8595130/prenoms-2025-nat_csv.zip",
            "notes": "Effectifs arrondis au multiple de 5. Avant 2012: France hors Mayotte. Une absence de ligne ne signifie pas zero.",
        },
        "names": names,
        "variant_groups": build_variant_groups(names),
        "name_culture": load_dictionary_entries(names),
        "name_stats": [stats_by_name.get(name, [0, 0, 0]) for name in names],
        "source_catalog": load_source_catalog(),
        "quality": {
            "min_year": int(df["year"].min()),
            "max_year": int(df["year"].max()),
            "year_count": int(df["year"].n_unique()),
            "sex_values": sorted(df["sex"].unique().to_list()),
            "year_totals": [[int(row["year"]), int(row["count"])] for row in year_counts.iter_rows(named=True)],
            "top_2025": [[row["first_name_original"], int(row["count"])] for row in top_2025.iter_rows(named=True)],
            "limits": "Donnees nationales France 1900-2025. Source.",
        },
        "rows": rows,
    }


def render_html(payload: dict) -> str:
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    escaped_payload = html.escape(payload_json, quote=False)
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Onoma - Anthroponym. Explore les prenoms personnels, leurs cultures et leurs histoires avec statistiques INSEE, variantes et origines documentees.">
<link rel="icon" href='data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="%23126a67"/><path d="M18 36c0-11 7-19 16-19s16 8 16 19c0 7-4 12-9 12-4 0-7-3-7-7V27h7v14c0 1 1 2 2 2 2 0 4-3 4-7 0-8-5-14-13-14s-13 6-13 14c0 8 5 14 13 14 3 0 6-1 9-3l3 5c-4 2-8 4-12 4-10 0-17-8-17-20z" fill="white"/></svg>'>
<title>Onoma - Anthroponym</title>
<style>
:root {{
  color-scheme: light;
  --bg: #1b1d22;
  --chrome: #f6f6f8;
  --surface: #ffffff;
  --soft: #f2f2f5;
  --panel: #ffffff;
  --ink: #161616;
  --muted: #74747b;
  --line: #e4e4e9;
  --accent: #0a84ff;
  --accent-2: #ff9500;
  --danger: #ff453a;
  --radius: 14px;
}}
* {{ box-sizing: border-box; }}
html {{ background: var(--bg); }}
body {{ margin: 0; min-height: 100dvh; padding: 28px; font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: radial-gradient(circle at 20% 0%, #2a2d35 0, #1b1d22 42%, #14161a 100%); color: var(--ink); font-variant-numeric: tabular-nums; }}
header {{ max-width: 1500px; margin: 0 auto; padding: 18px 22px 14px 112px; border: 1px solid rgba(255,255,255,.08); border-bottom: 1px solid var(--line); border-radius: 26px 26px 0 0; background: var(--chrome); position: relative; box-shadow: 0 22px 70px rgba(0,0,0,.34); }}
header::before {{ content: ""; position: absolute; left: 34px; top: 25px; width: 13px; height: 13px; border-radius: 50%; background: #ff5f57; box-shadow: 32px 0 0 #febc2e, 64px 0 0 #28c840; }}
.brand {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; }}
.brandMain {{ display: flex; align-items: center; gap: 10px; min-width: 0; }}
.brandText {{ display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; min-width: 0; }}
.brandActions {{ display: flex; align-items: center; gap: 8px; }}
.logoMark {{ width: 34px; height: 34px; border-radius: 10px; background: linear-gradient(135deg, var(--accent), #30b0c7); color: white; display: grid; place-items: center; font-weight: 900; font-size: 19px; box-shadow: inset 0 0 0 1px rgba(255,255,255,.28); }}
h1 {{ margin: 0; font-size: 24px; letter-spacing: 0; font-weight: 800; }}
.meta {{ color: var(--muted); font-size: 13px; }}
main {{ display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; max-width: 1500px; margin: 0 auto; padding: 14px 16px 18px; background: var(--surface); border-left: 1px solid rgba(255,255,255,.08); border-right: 1px solid rgba(255,255,255,.08); }}
section {{ min-width: 0; background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 12px; }}
label {{ display: block; font-size: 10px; font-weight: 750; margin: 0 0 4px; color: #58585f; white-space: nowrap; text-transform: uppercase; letter-spacing: 0; }}
input, select, button {{ font: inherit; }}
input, select {{ width: 100%; border: 1px solid #d2d2d7; border-radius: 9px; padding: 7px 10px; background: #fff; color: var(--ink); min-height: 34px; font-size: 13px; box-shadow: inset 0 1px 0 rgba(0,0,0,.02); }}
button {{ border: 1px solid #0875df; background: var(--accent); color: white; border-radius: 9px; padding: 7px 10px; cursor: pointer; min-height: 34px; white-space: nowrap; transition: transform .16s ease, background .16s ease, border-color .16s ease, box-shadow .16s ease; font-size: 13px; font-weight: 700; }}
button:hover {{ background: #0071e3; box-shadow: 0 5px 14px rgba(10,132,255,.22); }}
button:active {{ transform: translateY(1px); }}
button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible {{ outline: 2px solid #126a67; outline-offset: 2px; }}
button.secondary {{ background: #fff; color: #2f3037; border-color: #d2d2d7; }}
button.secondary:hover {{ background: #f2f2f5; box-shadow: none; }}
.controls {{ overflow-x: auto; }}
.controlLine {{ display: grid; grid-template-columns: 150px 58px minmax(350px, 1fr) 94px 126px 110px 128px 44px 44px 62px 68px; gap: 8px; align-items: end; min-width: 1310px; }}
.controlField {{ min-width: 0; }}
.controlButton {{ display: flex; align-items: end; }}
.cultureOnly {{ display: none; }}
.controls.showCulture .cultureOnly {{ display: block; }}
.controls.showCulture .controlLine {{ grid-template-columns: 160px 60px minmax(220px, 1fr) 100px 126px 112px 112px 112px 132px 40px 40px 70px 70px; min-width: 1360px; }}
.workspace {{ background: #fff; padding: 0; overflow: visible; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 7px 10px; align-items: center; margin: 0; padding: 10px 12px; background: #fbfbfd; border-bottom: 1px solid var(--line); }}
.chip {{ display: inline-flex; align-items: center; gap: 6px; color: var(--name-color); white-space: nowrap; font-size: 12px; font-weight: 800; }}
.chip input {{ width: auto; margin: 0; accent-color: currentColor; }}
.chip .legendItem {{ color: currentColor; }}
.removeName {{ display: inline-flex; align-items: center; justify-content: center; width: 18px; height: 18px; border: 1px solid #d2d2d7; border-radius: 99px; background: #fff; color: var(--danger); padding: 0; line-height: 1; font-weight: 800; cursor: pointer; font-size: 12px; min-height: 18px; }}
.removeName:hover {{ background: #fff1f0; border-color: var(--danger); box-shadow: none; }}
.hint {{ color: var(--muted); font-size: 11px; line-height: 1.25; margin: 4px 0 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.measureHelp {{ margin-top: 4px; min-height: 15px; color: #5a5148; font-size: 11px; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.periodField {{ min-width: 140px; }}
.periodHead {{ display: flex; justify-content: space-between; gap: 8px; font-size: 11px; font-weight: 800; color: #333; }}
.periodSliders {{ position: relative; height: 34px; display: grid; align-items: center; }}
.periodSliders input[type="range"] {{ grid-area: 1 / 1; width: 100%; padding: 0; min-height: 0; accent-color: var(--accent); background: transparent; }}
.periodInputs {{ display: none; }}
.urlBox {{ margin-top: 7px; font-size: 11px; display: grid; grid-template-columns: 96px 1fr; gap: 8px; align-items: center; }}
.urlBox label {{ margin: 0; }}
.urlBox input {{ font-size: 11px; padding: 5px 7px; min-height: 28px; }}
.sexToggle {{ display: grid; grid-template-columns: repeat(3, 1fr); border: 1px solid #d2d2d7; border-radius: 9px; overflow: hidden; min-height: 34px; background: #fff; padding: 2px; gap: 2px; }}
.sexBtn {{ border: 0; border-radius: 7px; background: transparent; color: #3a3a40; min-height: 28px; padding: 4px 6px; font-weight: 800; box-shadow: none; }}
.sexBtn:last-child {{ border-right: 0; }}
.sexBtn.active {{ background: var(--accent); color: #fff; }}
.visuallyHidden {{ position: absolute !important; width: 1px !important; height: 1px !important; overflow: hidden !important; clip: rect(0 0 0 0) !important; white-space: nowrap !important; }}
.controlMeta {{ margin-top: 8px; }}
.controlMeta summary {{ cursor: pointer; font-size: 11px; font-weight: 800; color: #4d463c; }}
.viewActions {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 7px; }}
.viewActions button {{ min-height: 28px; padding: 4px 7px; font-size: 11px; }}
.statusPill {{ color: var(--muted); font-size: 11px; }}
#chart {{ width: 100%; height: 500px; display: block; background: #fff; border: 0; border-radius: 0; }}
.chartWrap {{ position: relative; border-bottom: 1px solid var(--line); }}
.tooltip {{ position: absolute; pointer-events: auto; display: none; z-index: 2; max-width: 270px; border: 1px solid #1f2933; border-radius: 6px; padding: 7px 9px; background: rgba(255,255,255,.96); color: #111; box-shadow: 0 6px 18px rgba(0,0,0,.14); font-size: 13px; line-height: 1.35; }}
.tooltip strong {{ display: block; }}
.tooltip a {{ color: inherit; text-decoration: underline; text-underline-offset: 2px; }}
.toolbar {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; justify-content: space-between; margin-bottom: 8px; }}
.stats {{ color: var(--muted); font-size: 13px; }}
.cultureGrid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; padding: 12px; }}
.cultureCard {{ border: 1px solid var(--line); border-radius: 12px; padding: 10px; background: #fbfbfd; }}
.cultureCard strong {{ display: block; font-size: 13px; margin-bottom: 6px; }}
.cultureCard ol {{ margin: 0; padding-left: 20px; font-size: 13px; }}
.cultureCard li {{ margin: 3px 0; }}
.cultureMeta {{ color: var(--muted); font-size: 12px; }}
.chartLegend {{ display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; margin-top: 8px; padding: 8px 2px 0; font-size: 12px; color: #3f3a33; }}
.legendItem {{ display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }}
.legendLine {{ width: 26px; height: 0; border-top: 3px solid currentColor; }}
.legendLine.male {{ border-top-style: dashed; }}
.tagList {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }}
.tag {{ display:inline-flex; border:1px solid #d2d2d7; border-radius:6px; padding:2px 6px; font-size:11px; background:#fff; color:#5f6068; max-width: 160px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.variantPopup {{ position: relative; display: inline-block; }}
.variantPopup summary {{ cursor: pointer; color: #0b5f9a; font-weight: 800; text-decoration: underline; text-underline-offset: 2px; list-style: none; }}
.variantPopup summary::-webkit-details-marker {{ display: none; }}
.variantPopup[open] .variantPanel {{ display: block; }}
.variantPanel {{ display: none; position: absolute; z-index: 30; min-width: 220px; max-width: 360px; padding: 8px; border: 1px solid var(--line); border-radius: 6px; background: #fff; box-shadow: 0 8px 22px rgba(0,0,0,.16); text-align: left; }}
.variantPanel a {{ display: inline-block; margin: 2px 6px 2px 0; }}
.viewPanel {{ margin: 0; }}
.panelTitle {{ display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin: 2px 0 8px; }}
.panelTitle h2 {{ margin: 0; font-size: 15px; }}
.panelTitle span {{ color: var(--muted); font-size: 12px; }}
.cultureCompare {{ margin: 0; padding: 12px; overflow-x: auto; }}
.cultureCompare table {{ min-width: 980px; margin-top: 0; }}
.barCell {{ display: grid; grid-template-columns: 1fr auto; gap: 8px; align-items: center; min-width: 160px; }}
.barTrack {{ height: 8px; background: #eee7dd; border-radius: 99px; overflow: hidden; }}
.barFill {{ height: 100%; background: var(--accent); border-radius: 99px; }}
.moduleGrid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 10px; padding: 12px; border-top: 1px solid var(--line); background: #fbfbfd; }}
.module {{ border: 1px solid var(--line); border-radius: 12px; padding: 10px; background: #fff; min-height: 0; overflow-x: auto; }}
.module summary {{ cursor: pointer; font-weight: 800; font-size: 12px; }}
.alphaBadge {{ color: #d70015; font-size: 11px; font-weight: 900; margin-left: 6px; }}
.module h3 {{ margin: 0 0 8px; font-size: 13px; }}
.module p {{ margin: 5px 0; font-size: 13px; }}
.peakList {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 6px; margin-top: 6px; }}
.peakCard {{ display: block; border: 1px solid var(--line); border-radius: 10px; padding: 8px 9px; background: #fbfbfd; color: inherit; text-decoration: none; }}
.peakCard:hover {{ border-color: var(--accent); background: #eef6ff; }}
.peakCard strong {{ display: inline-block; margin-bottom: 3px; }}
.peakCard span {{ display: block; color: var(--muted); font-size: 12px; line-height: 1.25; }}
.module textarea {{ width: 100%; min-height: 96px; border: 1px solid #bdb7ac; border-radius: 6px; padding: 8px; font: 12px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
.miniActions {{ display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }}
.intentSearch {{ display: grid; grid-template-columns: 1fr 1fr auto auto; gap: 8px; align-items: end; }}
.intentSearch input {{ min-width: 220px; }}
.intentGroups {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }}
.intentGroup {{ border: 1px solid var(--line); border-radius: 10px; padding: 8px; background: #fbfbfd; }}
.intentGroup strong {{ display: block; margin-bottom: 6px; font-size: 11px; text-transform: uppercase; letter-spacing: .03em; }}
.presetRow {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }}
.presetRow button {{ padding: 4px 7px; min-height: 0; font-size: 11px; }}
.resultList {{ display: grid; gap: 6px; margin-top: 8px; }}
.resultItem {{ display: grid; grid-template-columns: 1fr auto auto; gap: 8px; align-items: center; border: 1px solid var(--line); border-radius: 10px; padding: 7px 9px; background: #fff; }}
.resultName {{ font-weight: 800; }}
.resultWhy {{ color: var(--muted); font-size: 12px; }}
.resultItem button {{ padding: 5px 8px; min-height: 0; font-size: 12px; }}
.hidden {{ display: none !important; }}
table {{ width: 100%; border-collapse: collapse; font-size: 12px; margin: 0; }}
th, td {{ padding: 7px 8px; border-bottom: 1px solid var(--line); text-align: right; }}
th:first-child, td:first-child, th:nth-child(2), td:nth-child(2), th:nth-child(3), td:nth-child(3), th:nth-child(4), td:nth-child(4) {{ text-align: left; }}
th {{ color: #5f6068; font-size: 11px; font-weight: 800; background: #f6f6f8; position: sticky; top: 0; z-index: 1; }}
th[data-sort] {{ cursor: pointer; user-select: none; white-space: nowrap; }}
th[data-sort]::after {{ content: ' ↕'; color: var(--muted); font-weight: 400; }}
th[data-sort].sortAsc::after {{ content: ' ↑'; color: var(--accent); font-weight: 800; }}
th[data-sort].sortDesc::after {{ content: ' ↓'; color: var(--accent); font-weight: 800; }}
tbody tr:hover {{ background: #f5f9ff; }}
.nameCell {{ display: inline-flex; align-items: center; gap: 8px; font-weight: 700; }}
.nameCell a {{ font-weight: 800; }}
.dot {{ display: inline-block; width: 11px; height: 11px; border-radius: 99px; border: 1px solid rgba(0,0,0,.25); }}
.birthCount {{ font-weight: 800; }}
.birthCount.sexM {{ color: #1f63d4; }}
.birthCount.sexF {{ color: #c2255c; }}
.birthCount.sexU {{ color: #555; }}
.metricLink {{ color: inherit; text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; }}
.metricLink:hover {{ color: #0b5f9a; }}
a {{ color: #0066cc; }}
a.bhLink {{ white-space: nowrap; font-weight: 800; }}
.sourceFooter {{ max-width: 1500px; margin: 0 auto 28px; padding: 14px 18px 18px; border: 1px solid rgba(255,255,255,.08); border-top: 1px solid var(--line); border-radius: 0 0 26px 26px; background: #fbfbfd; color: var(--muted); font-size: 12px; line-height: 1.5; box-shadow: 0 22px 70px rgba(0,0,0,.34); }}
@media print {{ .controls, .module, .urlBox, .hint {{ display:none !important; }} body {{ background:#fff; padding:0; }} header, main, .sourceFooter {{ max-width:none; box-shadow:none; border-radius:0; }} main {{ padding:0; }} section {{ border:0; }} #chart {{ height:520px; }} }}
@media (max-width: 900px) {{ body {{ padding: 10px; }} header {{ padding-left: 22px; border-radius: 18px 18px 0 0; }} header::before {{ display: none; }} main {{ padding: 10px; }} #chart {{ height: 420px; }} .controlLine {{ min-width: 1260px; }} .intentSearch, .intentGroups {{ grid-template-columns: 1fr; }} .sourceFooter {{ border-radius: 0 0 18px 18px; }} }}
@media (max-width: 900px) {{
  .controlLine, .controls.showCulture .controlLine {{ min-width: 0; grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .controlField:has(#namesInput), .periodField {{ grid-column: 1 / -1; }}
  .brand {{ flex-wrap: wrap; gap: 10px; }}
  .intentSearch input {{ min-width: 0; }}
  .module {{ min-width: 0; overflow-wrap: anywhere; overflow-x: auto; }}
  .moduleGrid {{ grid-template-columns: minmax(0, 1fr); }}
  .dataTable {{ overflow-x: auto; }}
  .dataTable table {{ min-width: 850px; }}
  .variantPanel {{ position: fixed; left: 16px; bottom: 16px; }}
  .periodSliders {{ height: auto; gap: 8px; }}
  .periodSliders input[type="range"] {{ grid-area: auto; min-height: 30px; }}
  .variantPanel {{ min-width: 180px; max-width: 240px; max-height: 180px; overflow: auto; }}
}}
@media print {{
  .dataTable table {{ table-layout: fixed; min-width: 0; font-size: 9px; }}
  .dataTable th, .dataTable td {{ white-space: normal; overflow-wrap: anywhere; padding: 5px 3px; }}
  .dataTable th {{ font-size: 9px; }}
  .nameCell {{ display: inline; }}
  .dataTable a.bhLink {{ white-space: normal; }}
}}
</style>
</head>
<body>
<!-- interface-block: 01-header-brand -->
<header>
  <div class="brand">
    <div class="brandMain"><div class="logoMark" aria-hidden="true">O</div><div class="brandText"><h1>Onoma</h1><div class="meta">Donnees nationales France 1900-2025. <a href="https://www.insee.fr/fr/statistiques/8595130?sommaire=8595113" target="_blank" rel="noopener">Source</a> · v{APP_VERSION}</div></div></div>
    <div class="brandActions"><button id="copyUrlBtn" class="secondary" type="button" title="Copier l'URL partageable">URL partageable</button><span id="urlState" class="statusPill"></span></div>
  </div>
</header>
<main>
  <!-- interface-block: 02-controls-search-selection -->
  <section class="controls">
    <div class="controlLine">
      <div class="controlField">
        <label for="suggestInput">Suggestion</label>
        <input id="suggestInput" list="nameList" placeholder="lou, moh, arn">
        <datalist id="nameList"></datalist>
        <div id="suggestHelp" class="measureHelp"></div>
      </div>
      <div class="controlButton">
        <button id="addBtn" type="button">Ajouter</button>
      </div>
      <div class="controlField">
        <label for="namesInput">Prenoms</label>
        <input id="namesInput" value="EMMA, GABRIEL, ARNAUD, MOHAMMED, JADE" spellcheck="false">
      </div>
      <div class="controlField sexField">
        <label for="sexSelect">Sexe</label>
        <select id="sexSelect" class="visuallyHidden" tabindex="-1" aria-hidden="true">
          <option value="">Tous</option>
          <option value="F">Filles</option>
          <option value="M">Garcons</option>
        </select>
        <div class="sexToggle" role="group" aria-label="Sexe">
          <button class="sexBtn active" type="button" data-sex="">Tous</button>
          <button class="sexBtn" type="button" data-sex="F">F</button>
          <button class="sexBtn" type="button" data-sex="M">M</button>
        </div>
      </div>
      <div class="controlField">
        <label for="measureSelect">Mesure</label>
        <select id="measureSelect">
          <option value="count">Naissances</option>
          <option value="frequency">Freq / 10k</option>
          <option value="rank">Rang</option>
          <option value="totalRank">Rang total</option>
        </select>
        <div id="measureHelp" class="measureHelp"></div>
      </div>
      <div class="controlField">
        <label for="viewSelect">Vue</label>
        <select id="viewSelect">
          <option value="year">Annee</option>
          <option value="decade">Decennie</option>
          <option value="culture">Culture</option>
          <option value="geography">Geographie (preparation)</option>
          <option value="map">Carte (preparation)</option>
          <option value="blocks">Pays/blocs (preparation)</option>
          <option value="import">Import (apercu)</option>
          <option value="saved">Vues</option>
          <option value="ontology">Ontologie</option>
          <option value="sources">Sources</option>
          <option value="quality">Qualite</option>
        </select>
      </div>
      <div class="controlField cultureOnly">
        <label for="originASelect">Origine A</label>
        <select id="originASelect"></select>
      </div>
      <div class="controlField cultureOnly">
        <label for="originBSelect">Origine B</label>
        <select id="originBSelect"></select>
      </div>
      <div class="controlField periodField">
        <div class="periodHead"><span>Periode</span><span id="periodLabel">2000-2025</span></div>
        <div class="periodSliders">
          <input id="fromRange" type="range" min="1900" max="2025" value="2000">
          <input id="toRange" type="range" min="1900" max="2025" value="2025">
        </div>
        <div class="periodInputs">
          <input id="fromInput" type="number" min="1900" max="2025" value="2000">
          <input id="toInput" type="number" min="1900" max="2025" value="2025">
        </div>
      </div>
      <div class="controlButton">
        <button id="pngBtn" class="secondary" type="button">PNG</button>
      </div>
      <div class="controlButton">
        <button id="pdfBtn" class="secondary" type="button">PDF</button>
      </div>
      <div class="controlButton">
        <button id="saveViewBtn" class="secondary" type="button">Sauver</button>
      </div>
      <div class="controlButton">
        <button id="loadViewBtn" class="secondary" type="button">Charger</button>
      </div>
    </div>
    <details class="controlMeta">
      <summary>Options / partage</summary>
      <p class="hint">Coche = visible. Croix = supprimer. L'URL garde la requete. Sauver/Charger utilise le stockage interne du navigateur.</p>
      <div class="urlBox">
        <label for="shareUrl">URL partageable</label>
        <input id="shareUrl" readonly>
      </div>
      <div class="viewActions">
        <button id="behindAdvancedBtn" class="secondary" type="button">Recherche externe (&#8599;)</button>
        <button id="openModulesBtn" class="secondary" type="button">Ouvrir modules</button>
        <button id="closeModulesBtn" class="secondary" type="button">Fermer modules</button>
        <span id="viewStoreStatus" class="statusPill"></span>
      </div>
    </details>
  </section>
  <!-- interface-block: 03-analysis-workspace -->
  <section class="workspace">
    <!-- interface-block: 03a-chart-legend -->
    <div id="visibility" class="chips"></div>
    <div class="cultureMeta">ligne pleine: F/U · pointille: M</div>
    <!-- interface-block: 03b-chart-canvas -->
    <div class="chartWrap">
      <canvas id="chart"></canvas>
      <div id="tooltip" class="tooltip"></div>
    </div>
    <!-- interface-block: 03c-data-table -->
    <div class="dataTable">
    <table>
      <thead><tr><th data-sort="name">Prenom</th><th data-sort="culture">Culture</th><th data-sort="origin">Origine</th><th>Variantes</th><th data-sort="year">Derniere annee</th><th data-sort="F">Naissances F</th><th data-sort="M">Naissances M</th><th data-sort="frequency">Freq / 10 000</th><th data-sort="totalRank">Rang total annee</th></tr></thead>
      <tbody id="tableBody"></tbody>
    </table>
    </div>
    <!-- interface-block: 03c-culture-top -->
    <div id="cultureTop" class="cultureGrid"></div>
    <!-- interface-block: 03d-culture-compare -->
    <div id="cultureCompare" class="viewPanel cultureCompare"></div>
    <!-- interface-block: 03e-view-modules -->
    <div id="modules" class="viewPanel moduleGrid"></div>
  </section>
</main>
<!-- interface-block: 04-source-footer -->
<section class="sourceFooter">
  <strong>Sources</strong><br>
  INSEE - Fichier des prenoms 2025:
  <a href="https://www.insee.fr/fr/statistiques/8595130?sommaire=8595113">page source</a>,
  <a href="https://www.insee.fr/fr/statistiques/fichier/8595130/prenoms-2025-nat_csv.zip">fichier national</a>.
  Behind the Name - sens, origine, usages, variantes et cultures:
  <a href="https://www.behindthename.com/names/search.php" target="_blank" rel="noopener">recherche prenom</a>,
  <a href="https://www.behindthename.com/name/jade" target="_blank" rel="noopener">exemple Jade</a>.
  Les chiffres viennent de l'INSEE; Behind the Name sert de source documentaire pour l'etymologie et les variantes.
  Effectifs arrondis au multiple de 5. Avant 2012: France hors Mayotte. Une absence de ligne ne signifie pas zero.
</section>
<script id="payload" type="application/json">{escaped_payload}</script>
<script>
const DATA = JSON.parse(document.getElementById('payload').textContent);
const NAMES = DATA.names;
const VARIANT_GROUPS = DATA.variant_groups || {{}};
const CULTURE_META = DATA.name_culture || {{}};
const NAME_STATS = DATA.name_stats || [];
const SOURCE_CATALOG = DATA.source_catalog || [];
const QUALITY = DATA.quality || {{}};
const SEX = ['F','M','U'];
const COLORS = ['#126a67','#b33f62','#4f6bed','#b56512','#6a4c93','#2f9e44','#d9480f','#0b7285','#ad2d2d','#5c940d','#7048e8','#087f5b'];
const MAX_NAMES = 12;
const INTENT_CONCEPT_PRESETS = ['populaire', 'force', 'douceur', 'pierre', 'pouvoir', 'amour', 'nature', 'rare', 'court', 'tendance'];
const INTENT_ORIGIN_PRESETS = ['arabe', 'germanique', 'hebraique', 'latin', 'espagnol', 'italien', 'celtique', 'africain', 'slave', 'nordique'];
// Les criteres portent sur les metadonnees, jamais sur les lettres du prenom.
const LANGUAGE_INTENT_ALIASES = {{
  ARABE: ['ARABE'], GERMANIQUE: ['GERMANIQUE'], HEBRAIQUE: ['HEBRAIQUE'],
  LATIN: ['LATIN'], ESPAGNOL: ['ESPAGNOL'], ITALIEN: ['ITALIEN'],
  CELTIQUE: ['CELTIQUE'], AFRICAIN: ['AFRICAIN'], SLAVE: ['SLAVE'], NORDIQUE: ['NORDIQUE'],
}};
const VALUE_RULES = [
  {{ label: 'force', fields: /\\b(FORCE|FORT|FORTE|PUISSANT|PUISSANTE|COURAGE)\\b/ }},
  {{ label: 'douceur', fields: /\\b(DOUCEUR|DOUX|DOUCE|TENDRESSE|TENDRE|PAIX|CALME)\\b/ }},
  {{ label: 'pierre', fields: /\\b(PIERRE|MINERAL|ROCHE)\\b/ }},
  {{ label: 'pouvoir', fields: /\\b(POUVOIR|REGNER|SOUVERAIN|SOUVERAINE|ROI|REINE)\\b/ }},
  {{ label: 'amour', fields: /\\b(AMOUR|AIMER|AIME|AIMEE)\\b/ }},
  {{ label: 'nature', fields: /\\b(NATURE|LUNE|PIERRE|MINERAL|FLEUR|EAU|TERRE|ARBRE|FORET|AIGLE)\\b/ }},
];
// Seuils explicites sur le cumul national 1900-2025 des variantes regroupees.
const POPULAR_MIN = 10000;
const RARE_MAX = 1000;
let hoverPoints = [];
let lastRows = [];
let lastNames = [];
const byName = new Map();
for (const r of DATA.rows) {{
  const name = NAMES[r[0]];
  if (!byName.has(name)) byName.set(name, []);
  byName.get(name).push(r);
}}

const el = id => document.getElementById(id);
const normalize = s => (s || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').replace(/[\\s-]+/g, ' ').toUpperCase().trim();
const displayName = name => normalize(name);
const escapeHtml = s => String(s || '').replace(/[&<>"']/g, ch => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[ch]));
const nameIndex = new Map(NAMES.map((n, i) => [n, i]));
const exactNameByKey = new Map(NAMES.map(n => [normalize(n), n]));
const aliasToCanonical = new Map(NAMES.map(n => [normalize(n), n]));
for (const [canonical, aliases] of Object.entries(VARIANT_GROUPS)) {{
  aliasToCanonical.set(normalize(canonical), canonical);
  for (const alias of aliases) aliasToCanonical.set(normalize(alias), canonical);
}}
function canonicalName(value) {{
  const key = normalize(value);
  return aliasToCanonical.get(key) || exactNameByKey.get(key) || String(value || '').toUpperCase();
}}
function variantsFor(name) {{
  const canonical = canonicalName(name);
  const aliases = VARIANT_GROUPS[canonical] || [canonical];
  return aliases.filter(alias => byName.has(alias));
}}
function statsFor(name) {{
  const stats = [0, 0, 0];
  for (const alias of variantsFor(name)) {{
    const item = NAME_STATS[nameIndex.get(alias)] || [0, 0, 0];
    stats[0] += item[0] || 0;
    stats[1] += item[1] || 0;
    stats[2] += item[2] || 0;
  }}
  return stats;
}}
function cultureFor(name) {{
  const canonical = canonicalName(name);
  return CULTURE_META[canonical] || CULTURE_META[name] || null;
}}
function cultureText(name) {{
  const meta = cultureFor(name);
  if (!meta) return 'culture non renseignee';
  return `${{shortCulture(meta.culture)}} · ${{shortOrigin(meta.origin)}}`;
}}
function shortenPhrase(value) {{
  return String(value || '')
    .replace(/\\s+et\\s+cultures?\\s+musulmanes?/gi, '')
    .replace(/\\s+occidentale/gi, '')
    .replace(/traditions?\\s+bibliques?/gi, 'biblique')
    .replace(/\\s+/g, ' ')
    .trim();
}}
function shortCulture(value) {{
  return shortenPhrase(value)
    .replace(/France;\\s*Europe\\s+occidentale/gi, 'France; Europe')
    .replace(/^monde\\s+arabe$/i, 'monde arabe');
}}
function shortOrigin(value) {{
  return shortenPhrase(value)
    .replace(/^origine\\s+/i, '')
    .replace(/^germinique$/i, 'germanique');
}}
function linkedCultureText(name) {{
  const meta = cultureFor(name);
  if (!meta) return '<span class="cultureMeta">culture non renseignee</span>';
  return `${{lookupLink('culture', meta.culture, shortCulture(meta.culture))}} · ${{lookupLink('origin', meta.origin, shortOrigin(meta.origin))}}`;
}}
function behindNameUrl(name) {{
  const meta = cultureFor(name);
  const key = normalize(name).toLowerCase();
  if (meta && meta.variant_urls && meta.variant_urls[key]) return meta.variant_urls[key];
  if (meta && normalize(canonicalName(name)) === normalize(name) && meta.url) return meta.url;
  return 'https://www.behindthename.com/names/search.php?terms=' + encodeURIComponent(name);
}}
function nameLink(name, label='') {{
  const text = label || displayName(name);
  return `<a class="bhLink" href="${{escapeHtml(behindNameUrl(name))}}" target="_blank" rel="noopener">${{escapeHtml(text)}} <span aria-hidden="true">(↗)</span></a>`;
}}
function behindAdvancedSearchUrl(names=parseNames(el('namesInput').value), keywords='') {{
  // Recherche textuelle BTN : ne pas envoyer les origines comme significations.
  const terms = String(keywords || '').trim() || names.map(displayName).join(' ');
  return 'https://www.behindthename.com/names/search.php?terms=' + encodeURIComponent(terms);
}}
function openBehindAdvanced(keywords='') {{
  window.open(behindAdvancedSearchUrl(parseNames(el('namesInput').value), keywords), '_blank', 'noopener');
}}
function variantLinks(list) {{
  return list.map(alias => nameLink(alias)).join(', ');
}}
function variantPopup(list) {{
  if (!list.length) return '<span class="cultureMeta">-</span>';
  return `<details class="variantPopup"><summary>${{list.length}} variantes</summary><div class="variantPanel">${{variantLinks(list)}}</div></details>`;
}}
// Liens Behind the Name autorises explicitement. Pas de fallback Wikipedia:
// si la culture/origine locale n'a pas de categorie BTN fiable, on affiche du
// texte simple non cliquable.
const BTN_USAGE_SLUGS = {{
  ARABE: 'arabic',
  MONDE_ARABE: 'arabic',
  GERMANIQUE: 'germanic',
  HEBRAIQUE: 'hebrew',
  BIBLIQUE: 'biblical',
  TRADITIONS_BIBLIQUES: 'biblical',
  ESPAGNOL: 'spanish',
  ITALIEN: 'italian',
  CELTIQUE: 'celtic',
  AFRICAIN: 'african',
  SLAVE: 'slavic',
  GREC: 'greek',
  GRECQUE: 'greek',
  PERSAN: 'persian',
}};
function usageSlugFor(value) {{
  const key = normalize(value).replace(/[^A-Z0-9]+/g, '_').replace(/^_+|_+$/g, '');
  if (BTN_USAGE_SLUGS[key]) return BTN_USAGE_SLUGS[key];
  return '';
}}
function lookupLink(kind, value, labelOverride='') {{
  const label = String(value || '').trim();
  if (!label) return '';
  const text = labelOverride || label;
  const originSlugs = {{ arabe: 'arabic', germanique: 'germanic', hebraique: 'hebrew', latin: 'latin', espagnol: 'spanish', italien: 'italian', celtique: 'celtic', slave: 'slavic', grec: 'greek' }};
  const slug = kind === 'origin' ? originSlugs[normalize(label).toLowerCase()] : usageSlugFor(label);
  if (!slug) return `<span>${{escapeHtml(text)}}</span>`;
  const category = kind === 'origin' ? 'origin' : 'usage';
  const url = `https://www.behindthename.com/names/${{category}}/${{slug}}`;
  return `<a class="bhLink" href="${{escapeHtml(url)}}" target="_blank" rel="noopener">${{escapeHtml(text)}} <span aria-hidden="true">(↗)</span></a>`;
}}
function originFor(name) {{
  const meta = cultureFor(name);
  return meta && meta.origin ? meta.origin : '';
}}
function cultureRuleUrl(value) {{
  const slug = usageSlugFor(value);
  return slug ? `https://www.behindthename.com/names/usage/${{slug}}` : '';
}}
function nameTags(name) {{
  // Origine et culture ont deja leurs propres colonnes dans le tableau:
  // pas de doublon "origine:"/"culture:" ici, seulement des infos non redondantes.
  const tags = [];
  const stats = statsFor(name);
  if (stats[2] > 0) tags.push('progression');
  if (stats[0] > 10000) tags.push('commun');
  return tags;
}}
function originOptions() {{
  return [...new Set(Object.values(CULTURE_META).map(meta => meta.origin).filter(Boolean))].sort((a, b) => a.localeCompare(b));
}}
function populateOriginSelects() {{
  const origins = originOptions();
  const first = origins[0] || '';
  const second = origins.find(origin => origin !== first) || first;
  for (const id of ['originASelect', 'originBSelect']) {{
    const select = el(id);
    if (!select || select.options.length) continue;
    select.innerHTML = origins.map(origin => `<option value="${{escapeHtml(origin)}}">${{escapeHtml(origin)}}</option>`).join('');
  }}
  if (el('originASelect') && !el('originASelect').value) el('originASelect').value = first;
  if (el('originBSelect') && !el('originBSelect').value) el('originBSelect').value = second;
}}
function syncOriginPair(changedId='') {{
  const a = el('originASelect');
  const b = el('originBSelect');
  const origins = originOptions();
  if (!a || !b || origins.length < 2) return;
  if (a.value && b.value && a.value === b.value) {{
    const replacement = origins.find(origin => origin !== a.value) || '';
    if (changedId === 'originBSelect') a.value = replacement;
    else b.value = replacement;
  }}
}}
function syncSexButtons() {{
  const value = el('sexSelect').value;
  document.querySelectorAll('.sexBtn').forEach(btn => btn.classList.toggle('active', btn.getAttribute('data-sex') === value));
}}
function syncPeriodFromInputs() {{
  let from = Math.max(1900, Math.min(2025, parseInt(el('fromInput').value || '1900', 10)));
  let to = Math.max(1900, Math.min(2025, parseInt(el('toInput').value || '2025', 10)));
  if (from > to) [from, to] = [to, from];
  el('fromInput').value = from;
  el('toInput').value = to;
  el('fromRange').value = from;
  el('toRange').value = to;
  el('periodLabel').textContent = `${{from}}-${{to}}`;
}}
function syncPeriodFromRanges(changedId='') {{
  let from = parseInt(el('fromRange').value || '1900', 10);
  let to = parseInt(el('toRange').value || '2025', 10);
  if (from > to) {{
    if (changedId === 'fromRange') to = from;
    else from = to;
  }}
  el('fromInput').value = from;
  el('toInput').value = to;
  el('fromRange').value = from;
  el('toRange').value = to;
  el('periodLabel').textContent = `${{from}}-${{to}}`;
}}
function variantLabel(name) {{
  const canonical = canonicalName(name);
  const variants = variantsFor(canonical).filter(alias => alias !== canonical);
  return variants.length ? `${{displayName(canonical)}} (variantes: ${{variants.map(displayName).join(', ')}})` : displayName(canonical);
}}
const parseNames = raw => [...new Set((raw || '').replaceAll(';', ',').split(',').map(x => x.trim()).filter(Boolean).map(x => {{
  return canonicalName(x);
}}))].slice(0, MAX_NAMES);

const annualTotalRank = (() => {{
  const groups = new Map();
  for (const r of DATA.rows) {{
    const name = canonicalName(NAMES[r[0]]);
    const year = r[2] + 1900;
    const sx = SEX[r[1]];
    for (const scope of ['ALL', sx]) {{
      const key = `${{year}}|${{scope}}`;
      if (!groups.has(key)) groups.set(key, new Map());
      const counts = groups.get(key);
      counts.set(name, (counts.get(name) || 0) + r[3]);
    }}
  }}
  const ranks = new Map();
  for (const [key, counts] of groups) {{
    [...counts.entries()]
      .sort((a, b) => b[1] - a[1] || displayName(a[0]).localeCompare(displayName(b[0])))
      .forEach(([name], index) => ranks.set(`${{key}}|${{name}}`, index + 1));
  }}
  return ranks;
}})();

function totalRankFor(row) {{
  const scope = el('sexSelect').value || 'ALL';
  return annualTotalRank.get(`${{row.year}}|${{scope}}|${{row.name}}`) || 0;
}}

function readState() {{
  const hash = location.hash.startsWith('#') ? location.hash.slice(1) : '';
  const p = new URLSearchParams(hash);
  if (p.get('names')) el('namesInput').value = p.get('names');
  if (p.has('visible')) {{
    state.visible = p.get('visible') ? p.get('visible').split(',').filter(Boolean).map(canonicalName) : [];
    state.visibleInitialized = true;
  }}
  if (p.get('sex') !== null) el('sexSelect').value = p.get('sex');
  if (p.get('measure')) el('measureSelect').value = p.get('measure');
  if (p.get('view')) el('viewSelect').value = p.get('view');
  populateOriginSelects();
  if (p.get('originA')) el('originASelect').value = p.get('originA');
  if (p.get('originB')) el('originBSelect').value = p.get('originB');
  syncOriginPair();
  if (p.get('from')) el('fromInput').value = p.get('from');
  if (p.get('to')) el('toInput').value = p.get('to');
  state.autoPeriod = p.get('autoPeriod') === '1';
  state.autoPeriodNamesKey = p.get('autoPeriodNames') || '';
}}

function writeState(names) {{
  const p = new URLSearchParams();
  p.set('names', names.map(displayName).join(','));
  p.set('visible', state.visible.filter(n => names.includes(n)).map(displayName).join(','));
  p.set('sex', el('sexSelect').value);
  p.set('from', el('fromInput').value);
  p.set('to', el('toInput').value);
  p.set('measure', el('measureSelect').value);
  p.set('view', el('viewSelect').value);
  if (el('originASelect').value) p.set('originA', el('originASelect').value);
  if (el('originBSelect').value) p.set('originB', el('originBSelect').value);
  if (state.autoPeriod) {{
    p.set('autoPeriod', '1');
    p.set('autoPeriodNames', names.join('|'));
  }}
  history.replaceState(null, '', '#' + p.toString());
  el('shareUrl').value = shareValue();
  const urlState = document.getElementById('urlState');
  if (urlState) urlState.textContent = state.autoPeriod ? 'Periode recalee' : '';
}}

function shareValue() {{
  if (location.protocol === 'file:') {{
    const filename = decodeURIComponent(location.pathname.split('/').pop() || 'onoma-standalone.html');
    return filename + location.hash;
  }}
  return location.href;
}}

const state = {{ visible: [], visibleInitialized: false, knownNames: [], moduleOpen: {{}}, autoPeriod: false, autoPeriodNamesKey: '', tableSort: {{ key: 'name', dir: 'asc' }} }};
const VIEW_STORE_KEY = 'prenomExplorer.view.v1';
const intentCache = new Map();
let renderScheduled = false;
let chartRenderScheduled = false;

function scheduleRender() {{
  if (renderScheduled) return;
  renderScheduled = true;
  requestAnimationFrame(() => {{
    renderScheduled = false;
    render();
  }});
}}

// Cause de lenteur (voir reports/performance-2026-08-13.md): le HTML embarque
// 724k lignes en JSON (~17 Mo a parser au chargement), et render() reconstruit
// tout: canvas + table + modules (innerHTML complet, listeners re-attaches).
// Pour un slider de periode ou un resize, seul le graphique change vraiment:
// scheduleChartRender() ne redessine que le canvas, render() complet ne se
// declenche qu'au relachement du slider (evenement change) ou a un vrai
// changement de selection/vue/mesure.
function scheduleChartRender() {{
  if (chartRenderScheduled) return;
  chartRenderScheduled = true;
  requestAnimationFrame(() => {{
    chartRenderScheduled = false;
    const names = parseNames(el('namesInput').value);
    const rows = selectedRows(names);
    draw(rows, names);
    writeState(names);
  }});
}}

function resetAutoPeriodIfNamesChanged(names) {{
  const key = names.join('|');
  if (!state.autoPeriod || !state.autoPeriodNamesKey || key === state.autoPeriodNamesKey) return;
  el('fromInput').value = 2000;
  el('toInput').value = 2025;
  state.autoPeriod = false;
  state.autoPeriodNamesKey = '';
  syncPeriodFromInputs();
}}

function updateSuggestions() {{
  const q = normalize(el('suggestInput').value);
  const list = el('nameList');
  list.innerHTML = '';
  el('suggestHelp').textContent = '';
  if (q.length < 2) return;
  const scored = new Map();
  for (const n of NAMES) {{
    const canonical = canonicalName(n);
    const aliases = variantsFor(canonical);
    const searchable = [canonical, variantLabel(canonical), cultureText(canonical), ...aliases].map(normalize).join(' ');
    if (!searchable.includes(q)) continue;
    const stats = statsFor(canonical);
    const starts = [canonical, ...aliases].some(alias => normalize(alias).startsWith(q)) ? 1 : 0;
    const score = starts * 1_000_000_000 + Math.max(0, stats[2]) * 20 + stats[0];
    const previous = scored.get(canonical);
    if (!previous || score > previous.score) scored.set(canonical, {{ name: canonical, score, stats }});
  }}
  const matches = [...scored.values()].sort((a, b) => b.score - a.score).slice(0, 40);
  for (const n of matches) {{
    const opt = document.createElement('option');
    const stats = n.stats;
    opt.value = displayName(n.name);
    opt.label = `${{variantLabel(n.name)}} · ${{cultureText(n.name)}} · total ${{stats[0].toLocaleString('fr-FR')}} · hausse ${{stats[2].toLocaleString('fr-FR')}}`;
    list.appendChild(opt);
  }}
  if (matches.length) {{
    const best = matches[0];
    const reason = best.stats[2] > 0 ? `decolle +${{best.stats[2].toLocaleString('fr-FR')}} depuis 2016-2020` : `commun ${{best.stats[0].toLocaleString('fr-FR')}} naissances`;
    el('suggestHelp').textContent = `${{variantLabel(best.name)}} · ${{cultureText(best.name)}} · ${{reason}}`;
  }}
}}

function addSuggested() {{
  const value = el('suggestInput').value.trim();
  if (!value) return;
  const current = parseNames(el('namesInput').value);
  const canon = canonicalName(value);
  if (canon && !current.includes(canon) && current.length < MAX_NAMES) current.push(canon);
  el('namesInput').value = current.map(displayName).join(', ');
  if (canon && !state.visible.includes(canon)) state.visible.push(canon);
  el('suggestInput').value = '';
  resetAutoPeriodIfNamesChanged(current);
  render();
}}

function removeName(name) {{
  const current = parseNames(el('namesInput').value).filter(n => n !== name);
  el('namesInput').value = current.map(displayName).join(', ');
  state.visible = state.visible.filter(n => n !== name);
  state.knownNames = state.knownNames.filter(n => n !== name);
  resetAutoPeriodIfNamesChanged(current);
  render();
}}

function renderVisibility(names) {{
  if (!state.visibleInitialized) {{
    state.visible = [...names];
    state.visibleInitialized = true;
  }} else {{
    for (const name of names) {{
      if (!state.knownNames.includes(name) && !state.visible.includes(name)) state.visible.push(name);
    }}
  }}
  state.visible = state.visible.filter(n => names.includes(n));
  state.knownNames = [...names];
  const box = el('visibility');
  box.innerHTML = '';
  names.forEach((name, i) => {{
    const label = document.createElement('div');
    label.className = 'chip';
    label.style.setProperty('--name-color', COLORS[i % COLORS.length]);
    const cb = document.createElement('input');
    cb.type = 'checkbox';
    cb.checked = state.visible.includes(name);
    cb.addEventListener('change', () => {{
      if (cb.checked && !state.visible.includes(name)) state.visible.push(name);
      if (!cb.checked) state.visible = state.visible.filter(n => n !== name);
      render();
    }});
    label.appendChild(cb);
    label.title = variantLabel(name);
    const solid = document.createElement('span');
    solid.className = 'legendItem';
    solid.innerHTML = `<span class="legendLine"></span>${{nameLink(name)}} F/U`;
    label.appendChild(solid);
    const dashed = document.createElement('span');
    dashed.className = 'legendItem';
    dashed.innerHTML = `<span class="legendLine male"></span>${{displayName(name)}} M`;
    label.appendChild(dashed);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'removeName';
    remove.title = 'Supprimer ' + name;
    remove.setAttribute('aria-label', 'Supprimer ' + name);
    remove.textContent = 'x';
    remove.addEventListener('click', event => {{
      event.preventDefault();
      event.stopPropagation();
      removeName(name);
    }});
    label.appendChild(remove);
    box.appendChild(label);
  }});
}}

function selectedRows(names) {{
  const sex = el('sexSelect').value;
  let from = Math.max(1900, Math.min(2025, parseInt(el('fromInput').value || '1900', 10)));
  let to = Math.max(1900, Math.min(2025, parseInt(el('toInput').value || '2025', 10)));
  if (from > to) [from, to] = [to, from];
  const visible = names.filter(n => state.visible.includes(n));
  const grouped = new Map();
  for (const name of visible) {{
    for (const alias of variantsFor(name)) {{
      const rows = byName.get(alias) || [];
      for (const r of rows) {{
        const year = r[2] + 1900;
        const sx = SEX[r[1]];
        if (year < from || year > to) continue;
        if (sex && sx !== sex) continue;
        const key = `${{name}}|${{sx}}|${{year}}`;
        const current = grouped.get(key) || {{ name, sex: sx, year, count: 0, rank: 0, frequency: 0, variants: [] }};
        current.count += r[3];
        current.frequency += r[5] / 100;
        if (r[4]) current.rank = current.rank ? Math.min(current.rank, r[4]) : r[4];
        if (alias !== name && !current.variants.includes(alias)) current.variants.push(alias);
        grouped.set(key, current);
      }}
    }}
  }}
  return [...grouped.values()].map(row => ({{ ...row, totalRank: totalRankFor(row) }}));
}}

function availableYearsForSelection(names) {{
  const sex = el('sexSelect').value;
  const visible = names.filter(n => state.visible.includes(n));
  const years = [];
  for (const name of visible) {{
    for (const alias of variantsFor(name)) {{
      const rows = byName.get(alias) || [];
      for (const r of rows) {{
        const sx = SEX[r[1]];
        if (sex && sx !== sex) continue;
        years.push(r[2] + 1900);
      }}
    }}
  }}
  return years;
}}

function replacementNamesForEmptySelection(names) {{
  const seeds = names.map(normalize).filter(Boolean);
  const scored = [];
  for (const n of NAMES) {{
    const stats = statsFor(n);
    if (!stats[0]) continue;
    const key = normalize(n);
    const related = seeds.some(seed => key.includes(seed.slice(0, 4)) || seed.includes(key.slice(0, 4)));
    if (!related) continue;
    scored.push({{ name: canonicalName(n), score: stats[0] + Math.max(0, stats[2]) * 10 }});
  }}
  const picked = [...new Map(scored.sort((a, b) => b.score - a.score).map(item => [item.name, item.name])).values()];
  if (picked.length) return picked.slice(0, Math.max(3, Math.min(MAX_NAMES, names.length || 5)));
  return ['EMMA', 'GABRIEL', 'JADE', 'MOHAMED', 'ARNAUD'].filter(n => byName.has(n));
}}

function repairEmptyGraph(names) {{
  const years = availableYearsForSelection(names);
  if (years.length) {{
    el('fromInput').value = Math.min(...years);
    el('toInput').value = Math.max(...years);
    state.autoPeriod = true;
    state.autoPeriodNamesKey = names.join('|');
    syncPeriodFromInputs();
    return names;
  }}
  const replacements = replacementNamesForEmptySelection(names);
  if (!replacements.length) return names;
  el('namesInput').value = replacements.map(displayName).join(', ');
  state.visible = [...replacements];
  state.visibleInitialized = true;
  state.knownNames = [...replacements];
  state.autoPeriod = false;
  state.autoPeriodNamesKey = '';
  return replacements;
}}

function decadeRows(rows) {{
  const grouped = new Map();
  for (const r of rows) {{
    const decade = Math.floor(r.year / 10) * 10;
    const key = `${{r.name}}|${{r.sex}}|${{decade}}`;
    const current = grouped.get(key) || {{ ...r, year: decade, count: 0, frequency: 0, rank: 0, totalRank: 0 }};
    current.count += r.count;
    current.frequency += r.frequency;
    current.rank = r.rank && current.rank ? Math.min(current.rank, r.rank) : (r.rank || current.rank);
    current.totalRank = r.totalRank && current.totalRank ? Math.min(current.totalRank, r.totalRank) : (r.totalRank || current.totalRank);
    grouped.set(key, current);
  }}
  return [...grouped.values()];
}}

function peakSummary(rows) {{
  if (!rows.length) return [];
  const byNameRows = new Map();
  for (const r of rows) {{
    if (!byNameRows.has(r.name)) byNameRows.set(r.name, []);
    byNameRows.get(r.name).push(r);
  }}
  return [...byNameRows.entries()].map(([name, items]) => {{
    const peakCount = [...items].sort((a, b) => b.count - a.count)[0];
    const peakFrequency = [...items].sort((a, b) => b.frequency - a.frequency)[0];
    const bestRank = [...items].filter(r => r.rank).sort((a, b) => a.rank - b.rank)[0];
    return {{ name, peakCount, peakFrequency, bestRank }};
  }});
}}

function draw(rows, names) {{
  hoverPoints = [];
  lastRows = rows;
  lastNames = names;
  const canvas = el('chart');
  const ratio = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = Math.max(280, rect.width) * ratio;
  canvas.height = Math.max(360, rect.height) * ratio;
  const ctx = canvas.getContext('2d');
  ctx.scale(ratio, ratio);
  const w = canvas.width / ratio, h = canvas.height / ratio;
  ctx.clearRect(0,0,w,h);
  ctx.fillStyle = '#fff';
  ctx.fillRect(0,0,w,h);
  const pad = {{l:74,r:22,t:34,b:44}};
  const view = el('viewSelect').value;
  const measure = el('measureSelect').value;
  if (view === 'decade') {{
    drawDecades(decadeRows(rows), names);
    return;
  }}
  const values = rows.map(r => r[measure]).filter(v => v > 0);
  const years = rows.map(r => r.year);
  if (!values.length || !years.length) {{
    ctx.fillStyle = '#666';
    ctx.font = '16px system-ui';
    ctx.fillText('Aucune donnee visible pour cette selection.', pad.l, 80);
    return;
  }}
  const minYear = Math.min(...years), maxYear = Math.max(...years);
  const rankLike = measure === 'rank' || measure === 'totalRank';
  const rawMinVal = Math.min(...values);
  const rawMaxVal = Math.max(...values);
  const useLogRank = rankLike && rawMaxVal / Math.max(1, rawMinVal) > 30;
  const minVal = rankLike ? rawMinVal : 0;
  const maxVal = rawMaxVal;
  const scaleVal = val => useLogRank ? Math.log10(Math.max(1, val)) : val;
  const scaledMin = rankLike ? scaleVal(minVal) : minVal;
  const scaledMax = rankLike ? scaleVal(maxVal) : maxVal;
  const x = year => pad.l + ((year - minYear) / Math.max(1, maxYear - minYear)) * (w - pad.l - pad.r);
  const bandWidth = (w - pad.l - pad.r) / Math.max(1, maxYear - minYear + 1);
  for (let year = minYear; year <= maxYear; year++) {{
    const xx = x(year) - bandWidth / 2;
    ctx.fillStyle = year % 2 === 0 ? '#fbf7ef' : '#ffffff';
    ctx.fillRect(Math.max(pad.l, xx), pad.t, Math.min(bandWidth, w - pad.r - Math.max(pad.l, xx)), h - pad.t - pad.b);
  }}
  const y = val => {{
    if (rankLike) return pad.t + ((scaleVal(val) - scaledMin) / Math.max(0.0001, scaledMax - scaledMin)) * (h - pad.t - pad.b);
    return h - pad.b - ((val - minVal) / Math.max(1, maxVal - minVal)) * (h - pad.t - pad.b);
  }};
  ctx.strokeStyle = '#e6ded2';
  ctx.lineWidth = 1;
  ctx.fillStyle = '#666';
  ctx.font = '12px system-ui';
  const measureTitle = measure === 'count' ? 'Naissances' : measure === 'frequency' ? 'Frequence / 10 000' : measure === 'rank' ? `Rang sexe - 1 est le plus frequent${{useLogRank ? ' - echelle log' : ''}}` : `Rang total annee - 1 est le plus frequent${{useLogRank ? ' - echelle log' : ''}}`;
  ctx.fillStyle = '#333';
  ctx.font = '700 12px system-ui';
  ctx.fillText(measureTitle, pad.l, 18);
  for (let i=0;i<=5;i++) {{
    let tickValue;
    if (rankLike) {{
      const scaled = scaledMin + i * (scaledMax - scaledMin) / 5;
      tickValue = useLogRank ? Math.round(Math.pow(10, scaled)) : Math.round(minVal + i * (maxVal - minVal) / 5);
    }} else {{
      tickValue = minVal + (5 - i) * (maxVal - minVal) / 5;
    }}
    const yy = rankLike ? y(tickValue) : pad.t + i * (h - pad.t - pad.b) / 5;
    ctx.beginPath(); ctx.moveTo(pad.l, yy); ctx.lineTo(w-pad.r, yy); ctx.stroke();
    ctx.fillStyle = '#5f574d';
    ctx.font = '11px system-ui';
    const label = rankLike ? `#${{tickValue.toLocaleString('fr-FR')}}` : tickValue.toLocaleString('fr-FR', {{ maximumFractionDigits: measure === 'frequency' ? 1 : 0 }});
    ctx.fillText(label, 8, yy + 4);
  }}
  ctx.strokeStyle = '#333';
  ctx.beginPath(); ctx.moveTo(pad.l, pad.t); ctx.lineTo(pad.l, h-pad.b); ctx.lineTo(w-pad.r, h-pad.b); ctx.stroke();
  ctx.fillText(String(minYear), pad.l, h-16);
  ctx.fillText(String(maxYear), w-pad.r-34, h-16);
  const visible = names.filter(n => state.visible.includes(n));
  const labelSlots = [];
  visible.forEach((name, i) => {{
    const series = rows.filter(r => r.name === name).sort((a,b) => a.year - b.year || a.sex.localeCompare(b.sex));
    const bySex = new Map();
    for (const r of series) {{
      const key = r.sex;
      if (!bySex.has(key)) bySex.set(key, []);
      bySex.get(key).push(r);
    }}
    for (const [sx, points] of bySex) {{
      ctx.strokeStyle = COLORS[names.indexOf(name) % COLORS.length];
      ctx.lineWidth = sx === 'M' ? 2 : 3;
      ctx.setLineDash(sx === 'M' ? [6,4] : []);
      ctx.beginPath();
      points.forEach((p, idx) => {{
        const xx = x(p.year), yy = y(p[measure]);
        if (idx === 0) ctx.moveTo(xx, yy); else ctx.lineTo(xx, yy);
        hoverPoints.push({{ x: xx, y: yy, color: COLORS[names.indexOf(name) % COLORS.length], row: p, measure }});
      }});
      ctx.stroke();
      ctx.fillStyle = COLORS[names.indexOf(name) % COLORS.length];
      for (const p of points) {{
        const xx = x(p.year), yy = y(p[measure]);
        ctx.beginPath(); ctx.arc(xx, yy, 2.4, 0, Math.PI * 2); ctx.fill();
      }}
      ctx.setLineDash([]);
      const last = points[points.length - 1];
      if (last) {{
        const lx = x(last.year), ly = y(last[measure]);
        const label = displayName(name);
        ctx.font = '800 12px system-ui';
        const textW = ctx.measureText(label).width;
        const tx = Math.min(w - pad.r - textW - 10, lx + 7);
        let ty = Math.max(pad.t + 12, Math.min(h - pad.b - 4, ly - 4));
        while (labelSlots.some(slot => Math.abs(slot.x - tx) < textW + 18 && Math.abs(slot.y - ty) < 16)) {{
          ty = Math.max(pad.t + 12, ty - 16);
        }}
        labelSlots.push({{ x: tx, y: ty }});
        ctx.fillStyle = 'rgba(255,255,255,.86)';
        ctx.fillRect(tx - 4, ty - 11, textW + 8, 15);
        ctx.fillStyle = COLORS[names.indexOf(name) % COLORS.length];
        ctx.fillText(label, tx, ty);
      }}
    }}
  }});
}}

function drawDecades(rows, names) {{
  hoverPoints = [];
  lastRows = rows;
  lastNames = names;
  const canvas = el('chart');
  const ratio = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = Math.max(280, rect.width) * ratio;
  canvas.height = Math.max(360, rect.height) * ratio;
  const ctx = canvas.getContext('2d');
  ctx.scale(ratio, ratio);
  const w = canvas.width / ratio, h = canvas.height / ratio;
  ctx.clearRect(0,0,w,h);
  ctx.fillStyle = '#fff';
  ctx.fillRect(0,0,w,h);
  const measure = el('measureSelect').value;
  const pad = {{l:58,r:22,t:24,b:44}};
  const values = rows.map(r => r[measure]).filter(v => v > 0);
  if (!values.length) {{
    ctx.fillStyle = '#666';
    ctx.font = '16px system-ui';
    ctx.fillText('Aucune donnee visible pour cette selection.', pad.l, 80);
    return;
  }}
  const decades = [...new Set(rows.map(r => r.year))].sort((a, b) => a - b);
  const visible = names.filter(n => state.visible.includes(n));
  const maxVal = Math.max(...values);
  const plotW = w - pad.l - pad.r;
  const plotH = h - pad.t - pad.b;
  ctx.strokeStyle = '#e6ded2';
  ctx.fillStyle = '#666';
  ctx.font = '12px system-ui';
  for (let i=0;i<=5;i++) {{
    const yy = pad.t + i * plotH / 5;
    ctx.beginPath(); ctx.moveTo(pad.l, yy); ctx.lineTo(w-pad.r, yy); ctx.stroke();
  }}
  const groupW = plotW / Math.max(1, decades.length);
  const barW = Math.max(3, groupW / Math.max(1, visible.length) * .72);
  decades.forEach((decade, dIndex) => {{
    const groupX = pad.l + dIndex * groupW;
    ctx.fillStyle = decade % 20 === 0 ? '#fbf7ef' : '#ffffff';
    ctx.fillRect(groupX, pad.t, groupW, plotH);
    ctx.fillStyle = '#666';
    ctx.fillText(String(decade), groupX + 4, h - 16);
    visible.forEach((name, nIndex) => {{
      const item = rows.find(r => r.name === name && r.year === decade);
      if (!item || !item[measure]) return;
      const value = item[measure];
      const bh = value / Math.max(1, maxVal) * plotH;
      const x = groupX + nIndex * barW + 4;
      const y = h - pad.b - bh;
      const color = COLORS[names.indexOf(name) % COLORS.length];
      ctx.fillStyle = color;
      ctx.fillRect(x, y, barW - 2, bh);
      hoverPoints.push({{ x: x + barW/2, y, color, row: item, measure }});
    }});
  }});
  ctx.strokeStyle = '#333';
  ctx.beginPath(); ctx.moveTo(pad.l, pad.t); ctx.lineTo(pad.l, h-pad.b); ctx.lineTo(w-pad.r, h-pad.b); ctx.stroke();
}}

function formatMeasure(row, measure) {{
  if (measure === 'count') return row.count.toLocaleString('fr-FR') + ' naissances';
  if (measure === 'frequency') return row.frequency.toLocaleString('fr-FR', {{ maximumFractionDigits: 2 }}) + ' / 10 000';
  if (measure === 'rank') return 'rang sexe ' + row.rank + ' · rang total annee ' + (row.totalRank || '');
  if (measure === 'totalRank') return 'rang total annee ' + (row.totalRank || '');
  return String(row[measure]);
}}

function showTooltip(event) {{
  const canvas = el('chart');
  const tip = el('tooltip');
  const rect = canvas.getBoundingClientRect();
  const x = event.clientX - rect.left;
  const y = event.clientY - rect.top;
  let best = null;
  let bestDist = Infinity;
  for (const point of hoverPoints) {{
    const dx = point.x - x, dy = point.y - y;
    const dist = Math.sqrt(dx * dx + dy * dy);
    if (dist < bestDist) {{ best = point; bestDist = dist; }}
  }}
  if (!best || bestDist > 18) {{
    tip.style.display = 'none';
    return;
  }}
  tip.style.display = 'block';
  tip.style.left = Math.min(rect.width - 250, Math.max(8, best.x + 12)) + 'px';
  tip.style.top = Math.max(8, best.y - 42) + 'px';
  tip.style.borderColor = best.color;
  const knownVariants = variantsFor(best.row.name).filter(alias => alias !== canonicalName(best.row.name));
  const variantText = knownVariants.length ? `<br><span>variantes connues: ${{variantLinks(knownVariants)}}</span>` : '';
  const includedText = best.row.variants && best.row.variants.length ? `<br><span>inclut dans ce point: ${{variantLinks(best.row.variants)}}</span>` : '';
  const cultureLine = `<br><span>${{linkedCultureText(best.row.name)}}</span>`;
  const totalRankLine = best.row.totalRank ? `<br><span>rang total annee: ${{best.row.totalRank}}</span>` : '';
  const sourceLine = `<br><span>source nom: ${{nameLink(best.row.name, 'Behind the Name')}}</span>`;
  tip.innerHTML = `<strong style="color:${{best.color}}">${{displayName(best.row.name)}} · ${{best.row.sex}} · ${{best.row.year}}</strong>${{formatMeasure(best.row, best.measure)}}${{totalRankLine}}${{cultureLine}}${{variantText}}${{includedText}}${{sourceLine}}`;
}}

function renderTable(rows) {{
  const body = el('tableBody');
  body.innerHTML = '';
  const sourceUrl = DATA.meta.source_page;
  const latest = new Map();
  for (const r of rows) {{
    const key = r.name;
    const current = latest.get(key) || {{ name: r.name, year: 0, F: 0, M: 0, U: 0, frequency: 0, totalRank: 0 }};
    if (r.year >= current.year) {{
      current.year = r.year;
      current.frequency += r.frequency;
      current.totalRank = r.totalRank || current.totalRank;
      current[r.sex] = r.count;
    }}
    latest.set(key, current);
  }}
  const sortKey = state.tableSort.key;
  const direction = state.tableSort.dir === 'asc' ? 1 : -1;
  document.querySelectorAll('th[data-sort]').forEach(th => {{
    th.classList.toggle('sortAsc', th.dataset.sort === sortKey && direction === 1);
    th.classList.toggle('sortDesc', th.dataset.sort === sortKey && direction === -1);
  }});
  const valueFor = row => {{
    const meta = cultureFor(row.name) || {{}};
    if (sortKey === 'name') return displayName(row.name);
    if (sortKey === 'culture') return meta.culture || '';
    if (sortKey === 'origin') return meta.origin || '';
    return Number(row[sortKey] || 0);
  }};
  const sorted = [...latest.values()].sort((a, b) => {{
    const av = valueFor(a), bv = valueFor(b);
    if (typeof av === 'number' && typeof bv === 'number') return (av - bv) * direction || displayName(a.name).localeCompare(displayName(b.name));
    return String(av).localeCompare(String(bv)) * direction || displayName(a.name).localeCompare(displayName(b.name));
  }});
  for (const r of sorted) {{
    const tr = document.createElement('tr');
    const color = COLORS[lastNames.indexOf(r.name) % COLORS.length];
    const meta = cultureFor(r.name);
    const nameText = displayName(r.name);
    const linkedName = meta && meta.url ? nameLink(r.name, nameText) : nameText;
    const tags = nameTags(r.name).slice(0, 5).map(tag => `<span class="tag">${{escapeHtml(tag)}}</span>`).join('');
    const nameCell = `<span class="nameCell"><span class="dot" style="background:${{color}}"></span>${{linkedName}}</span><div class="tagList">${{tags}}</div>`;
    const culture = meta && meta.culture ? lookupLink('culture', meta.culture, shortCulture(meta.culture)) : '';
    const origin = meta && meta.origin ? lookupLink('origin', meta.origin, shortOrigin(meta.origin)) : '';
    const variants = variantsFor(r.name).filter(alias => alias !== canonicalName(r.name));
    const variantCell = variantPopup(variants);
    const sourceTitle = `Source INSEE ${{nameText}} ${{r.year}}`;
    const linkMetric = value => `<a class="metricLink" href="${{sourceUrl}}" target="_blank" rel="noopener" title="${{escapeHtml(sourceTitle)}}">${{value}}</a>`;
    tr.style.borderLeft = `5px solid ${{color}}`;
    tr.innerHTML = `<td>${{nameCell}}</td><td>${{culture}}</td><td>${{origin}}</td><td>${{variantCell}}</td><td>${{linkMetric(r.year)}}</td><td><span class="birthCount sexF">${{r.F ? linkMetric(r.F.toLocaleString('fr-FR')) : ''}}</span></td><td><span class="birthCount sexM">${{r.M ? linkMetric(r.M.toLocaleString('fr-FR')) : ''}}</span></td><td>${{linkMetric(r.frequency.toFixed(2))}}</td><td>${{r.totalRank ? linkMetric(r.totalRank) : ''}}</td>`;
    body.appendChild(tr);
  }}
}}

function renderCultureTop(rows) {{
  const box = el('cultureTop');
  if (el('viewSelect').value !== 'culture') {{
    box.innerHTML = '';
    box.classList.add('hidden');
    return;
  }}
  box.classList.remove('hidden');
  box.innerHTML = '';
  let from = Math.max(1900, Math.min(2025, parseInt(el('fromInput').value || '1900', 10)));
  let to = Math.max(1900, Math.min(2025, parseInt(el('toInput').value || '2025', 10)));
  if (from > to) [from, to] = [to, from];
  const byCulture = new Map();
  for (const raw of DATA.rows) {{
    const year = raw[2] + 1900;
    if (year < from || year > to) continue;
    const canonical = canonicalName(NAMES[raw[0]]);
    const sex = SEX[raw[1]];
    const meta = cultureFor(canonical);
    if (!meta) continue;
    const culture = meta.culture;
    if (!byCulture.has(culture)) byCulture.set(culture, {{ all: new Map(), F: new Map(), M: new Map() }});
    const names = byCulture.get(culture);
    const current = names.all.get(canonical) || {{ name: canonical, count: 0, origin: meta.origin, url: meta.url }};
    current.count += raw[3];
    names.all.set(canonical, current);
    if (sex === 'F' || sex === 'M') {{
      const sexMap = names[sex];
      const sexCurrent = sexMap.get(canonical) || {{ name: canonical, count: 0, origin: meta.origin, url: meta.url }};
      sexCurrent.count += raw[3];
      sexMap.set(canonical, sexCurrent);
    }}
  }}
  const topList = map => [...map.values()].sort((a, b) => b.count - a.count || displayName(a.name).localeCompare(displayName(b.name)));
  for (const [culture, values] of [...byCulture.entries()].sort((a, b) => a[0].localeCompare(b[0]))) {{
    const top = topList(values.all).slice(0, 3);
    const girls = topList(values.F).slice(0, 2);
    const boys = topList(values.M).slice(0, 2);
    if (!top.length) continue;
    const card = document.createElement('div');
    card.className = 'cultureCard';
    const row = item => `<li>${{item.url ? nameLink(item.name) : displayName(item.name)}} <span class="cultureMeta">${{item.count.toLocaleString('fr-FR')}} · ${{escapeHtml(shortOrigin(item.origin))}}</span></li>`;
    card.innerHTML = `<strong>${{lookupLink('culture', culture, shortCulture(culture))}}</strong><ol>${{top.map(row).join('')}}</ol><div class="cultureMeta"><strong>2 filles</strong></div><ol>${{girls.map(row).join('') || '<li class="cultureMeta">ND</li>'}}</ol><div class="cultureMeta"><strong>2 garçons</strong></div><ol>${{boys.map(row).join('') || '<li class="cultureMeta">ND</li>'}}</ol>`;
    box.appendChild(card);
  }}
}}

function renderCultureCompare() {{
  const box = el('cultureCompare');
  if (el('viewSelect').value !== 'culture') {{
    box.innerHTML = '';
    box.classList.add('hidden');
    return;
  }}
  box.classList.remove('hidden');
  const sex = el('sexSelect').value;
  let from = Math.max(1900, Math.min(2025, parseInt(el('fromInput').value || '1900', 10)));
  let to = Math.max(1900, Math.min(2025, parseInt(el('toInput').value || '2025', 10)));
  if (from > to) [from, to] = [to, from];
  const selectedOrigins = [el('originASelect').value, el('originBSelect').value].filter(Boolean);
  const byOrigin = new Map();
  for (const raw of DATA.rows) {{
    const year = raw[2] + 1900;
    const sx = SEX[raw[1]];
    if (year < from || year > to) continue;
    if (sex && sx !== sex) continue;
    const canonical = canonicalName(NAMES[raw[0]]);
    const meta = cultureFor(canonical);
    if (!meta) continue;
    const origin = originFor(canonical);
    if (selectedOrigins.length && !selectedOrigins.includes(origin)) continue;
    if (!byOrigin.has(origin)) byOrigin.set(origin, new Map());
    const names = byOrigin.get(origin);
    const current = names.get(canonical) || {{ name: canonical, count: 0, startCount: 0, endCount: 0, frequency: 0, bestRank: 0, totalRank: 0, culture: meta ? meta.culture : 'ND', origin, url: meta ? meta.url : '' }};
    current.count += raw[3];
    if (year === from) current.startCount += raw[3];
    if (year === to) current.endCount += raw[3];
    current.frequency += raw[5] / 100;
    current.bestRank = raw[4] && current.bestRank ? Math.min(current.bestRank, raw[4]) : (raw[4] || current.bestRank);
    const candidateTotalRank = annualTotalRank.get(`${{year}}|${{sex || 'ALL'}}|${{canonical}}`) || 0;
    current.totalRank = candidateTotalRank && current.totalRank ? Math.min(current.totalRank, candidateTotalRank) : (candidateTotalRank || current.totalRank);
    names.set(canonical, current);
  }}
  const groups = [...byOrigin.entries()]
    .map(([origin, map]) => [origin, [...map.values()].sort((a, b) => b.count - a.count || displayName(a.name).localeCompare(displayName(b.name))).slice(0, 25)])
    .filter(([, items]) => items.length);
  if (!groups.length) {{
    box.innerHTML = '<div class="panelTitle"><h2>Top par origine</h2><span>Aucun prénom documenté pour cette sélection.</span></div>';
    return;
  }}
  const maxCount = Math.max(...groups.flatMap(([, items]) => items.map(item => item.count)), 1);
  box.innerHTML = `<div class="panelTitle"><h2>Top 25 des prenoms par origine</h2><span>${{from}}-${{to}} · ${{sex || 'tous sexes'}} · comparaison ${{groups.map(([origin]) => origin).join(' / ')}}</span></div>` + groups.map(([origin, items]) => `
    <div class="cultureCard">
      <strong>${{lookupLink('origin', origin, shortOrigin(origin))}}</strong>
      <table>
        <thead><tr><th>#</th><th>Prenom</th><th>Culture</th><th>Naissances</th><th>Progression</th><th>Freq</th><th>Meilleur rang</th></tr></thead>
        <tbody>
          ${{items.map((item, index) => {{
            const width = Math.max(2, item.count / maxCount * 100);
            const name = item.url ? nameLink(item.name) : displayName(item.name);
            const pct = item.startCount ? ((item.endCount - item.startCount) / item.startCount * 100) : null;
            const pctText = pct === null ? 'ND' : `${{pct >= 0 ? '+' : ''}}${{pct.toFixed(1)}}%`;
            return `<tr><td>${{index + 1}}</td><td>${{name}}</td><td>${{lookupLink('culture', item.culture, shortCulture(item.culture))}}</td><td><div class="barCell"><div class="barTrack"><div class="barFill" style="width:${{width}}%"></div></div><span>${{item.count.toLocaleString('fr-FR')}}</span></div></td><td>${{pctText}}</td><td>${{item.frequency.toFixed(2)}}</td><td>${{item.bestRank || item.totalRank || ''}}</td></tr>`;
          }}).join('')}}
        </tbody>
      </table>
    </div>
  `).join('');
}}

function currentConfig(names) {{
  return {{
    page: 'html_autonome',
    names: names.map(displayName),
    visible_names: state.visible.filter(n => names.includes(n)).map(displayName),
    sex: el('sexSelect').value || null,
    year_start: Number(el('fromInput').value),
    year_end: Number(el('toInput').value),
    measure: el('measureSelect').value,
    view: el('viewSelect').value,
    origin_a: el('originASelect').value || null,
    origin_b: el('originBSelect').value || null,
    source: DATA.meta.source_page
  }};
}}

function moduleKey(detail, index=0) {{
  return detail.getAttribute('data-module') || (detail.querySelector('summary') ? detail.querySelector('summary').textContent.trim() : 'module-' + index);
}}

function readModuleState() {{
  const result = {{ ...state.moduleOpen }};
  document.querySelectorAll('#modules details.module').forEach((detail, index) => {{
    result[moduleKey(detail, index)] = detail.open;
  }});
  return result;
}}

function applyModuleState() {{
  document.querySelectorAll('#modules details.module').forEach((detail, index) => {{
    const key = moduleKey(detail, index);
    if (Object.prototype.hasOwnProperty.call(state.moduleOpen, key)) detail.open = !!state.moduleOpen[key];
  }});
}}

function wireModuleState() {{
  applyModuleState();
  document.querySelectorAll('#modules details.module').forEach((detail, index) => {{
    const key = moduleKey(detail, index);
    detail.addEventListener('toggle', () => {{
      state.moduleOpen[key] = detail.open;
      // Un changement de panneau ne doit pas ecraser la vue sauvee explicitement.
      try {{ localStorage.setItem(VIEW_STORE_KEY + '.modules', JSON.stringify(state.moduleOpen)); }} catch (error) {{}}
    }});
  }});
}}

function setAllModules(open) {{
  document.querySelectorAll('#modules details.module').forEach((detail, index) => {{
    detail.open = open;
    state.moduleOpen[moduleKey(detail, index)] = open;
  }});
  try {{ localStorage.setItem(VIEW_STORE_KEY + '.modules', JSON.stringify(state.moduleOpen)); }} catch (error) {{}}
}}

function writeInternalCookie(name, value) {{
  try {{
    document.cookie = `${{name}}=${{encodeURIComponent(value)}}; max-age=31536000; path=/; SameSite=Lax`;
  }} catch (error) {{
    // localStorage reste le support fiable en file://.
  }}
}}

function readInternalCookie(name) {{
  try {{
    const item = document.cookie.split('; ').find(row => row.startsWith(name + '='));
    return item ? decodeURIComponent(item.slice(name.length + 1)) : '';
  }} catch (error) {{
    return '';
  }}
}}

function storedViewPayload(names=parseNames(el('namesInput').value)) {{
  return {{
    ...currentConfig(names),
    module_open: readModuleState(),
    saved_at: new Date().toISOString()
  }};
}}

function persistView(label='sauvee') {{
  const payload = storedViewPayload();
  const text = JSON.stringify(payload);
  try {{ localStorage.setItem(VIEW_STORE_KEY, text); }} catch (error) {{}}
  writeInternalCookie(VIEW_STORE_KEY, text);
  const status = document.getElementById('viewStoreStatus');
  if (status) status.textContent = `Vue ${{label}}`;
}}

function readStoredView() {{
  let text = '';
  try {{ text = localStorage.getItem(VIEW_STORE_KEY) || ''; }} catch (error) {{}}
  if (!text) text = readInternalCookie(VIEW_STORE_KEY);
  if (!text) return null;
  try {{ return JSON.parse(text); }} catch (error) {{ return null; }}
}}

function restoreStoredView() {{
  const payload = readStoredView();
  const status = document.getElementById('viewStoreStatus');
  if (!payload) {{
    if (status) status.textContent = 'Aucune vue sauvee';
    return;
  }}
  state.moduleOpen = payload.module_open || {{}};
  applyConfigPayload(JSON.stringify(payload));
  if (status) status.textContent = 'Vue chargee';
}}

function downloadText(filename, text, type='application/json') {{
  const blob = new Blob([text], {{ type }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}}

function applyConfigPayload(raw) {{
  const cfg = JSON.parse(raw);
  if (Array.isArray(cfg.names)) el('namesInput').value = cfg.names.join(', ');
  if (Array.isArray(cfg.visible_names)) state.visible = cfg.visible_names.map(canonicalName);
  if (cfg.sex !== undefined && cfg.sex !== null) el('sexSelect').value = cfg.sex;
  if (cfg.year_start) el('fromInput').value = cfg.year_start;
  if (cfg.year_end) el('toInput').value = cfg.year_end;
  if (cfg.measure) el('measureSelect').value = cfg.measure;
  if (cfg.view) el('viewSelect').value = cfg.view;
  if (cfg.origin_a) el('originASelect').value = cfg.origin_a;
  if (cfg.origin_b) el('originBSelect').value = cfg.origin_b;
  state.visibleInitialized = true;
  render();
}}

function matchCondition(name, condition) {{
  const field = condition.field || 'first_name';
  const op = condition.operator || 'contains';
  const value = normalize(condition.value || '');
  const meta = cultureFor(name) || {{}};
  const stats = statsFor(name);
  const textByField = {{
    first_name: displayName(name),
    culture: meta.culture || '',
    origin: meta.origin || '',
    meaning: meta.meaning || '',
  }};
  if (field === 'total_count') {{
    const numeric = Number(condition.value || 0);
    if (op === 'gt') return stats[0] > numeric;
    if (op === 'gte') return stats[0] >= numeric;
    if (op === 'lt') return stats[0] < numeric;
    if (op === 'lte') return stats[0] <= numeric;
  }}
  const text = normalize(textByField[field] || '');
  if (op === 'equals') return text === value;
  if (op === 'starts_with') return text.startsWith(value);
  return text.includes(value);
}}

function runBooleanNameQuery(raw) {{
  const tree = JSON.parse(raw);
  const operator = String(tree.operator || 'AND').toUpperCase() === 'OR' ? 'OR' : 'AND';
  const conditions = Array.isArray(tree.conditions) ? tree.conditions : [];
  if (!conditions.length) return [];
  const matches = [];
  for (const name of NAMES) {{
    const canonical = canonicalName(name);
    if (matches.includes(canonical)) continue;
    const results = conditions.map(condition => matchCondition(canonical, condition));
    const ok = operator === 'OR' ? results.some(Boolean) : results.every(Boolean);
    if (ok) matches.push(canonical);
    if (matches.length >= MAX_NAMES) break;
  }}
  return matches;
}}

function runBuilderQuery(raw) {{
  // Constructeur accessible depuis la vue principale: grammaire compacte
  // "NOM & NOM" (prenoms exacts) ou "origine + concept" (delegue au moteur
  // d'intention). Le JSON avance (requete booleenne structuree) reste
  // supporte pour compatibilite si le texte commence par "{{".
  const text = String(raw || '').trim();
  if (!text) return [];
  if (text.startsWith('{{')) {{
    try {{ return runBooleanNameQuery(text); }} catch (error) {{ return []; }}
  }}
  if (text.includes('&')) {{
    const names = text.split('&').map(part => canonicalName(part.trim())).filter(name => byName.has(name));
    if (names.length === text.split('&').length) return [...new Set(names)].slice(0, MAX_NAMES);
    return [];
  }}
  const intentQuery = text.replace(/[&+]/g, ' ');
  return runIntentQuery(intentQuery, MAX_NAMES).map(item => item.name);
}}

function intentTokens(raw) {{
  const text = normalize(String(raw || '').replace(/\\b(culture|origine|origin):\\s*[^,;\\s]+/gi, ' '));
  return text.split(/[^A-Z0-9]+/).filter(token => token.length > 1);
}}

function structuredIntentFilters(raw) {{
  const filters = [];
  String(raw || '').replace(/\\b(culture|origine|origin):\\s*([^,;\\s]+)/gi, (_, key, value) => {{
    filters.push({{ field: key.toLowerCase().startsWith('origin') || key.toLowerCase().startsWith('origine') ? 'origin' : 'culture', value: normalize(value) }});
    return '';
  }});
  return filters;
}}

function languageIntentMatches(tokens, fields) {{
  const words = fields.split(/[^A-Z]+/);
  return tokens.filter(token => LANGUAGE_INTENT_ALIASES[token]?.some(word => words.includes(word)));
}}

function scoreIntentName(name, raw) {{
  return scoreIntentCandidate(name, raw, cultureFor(name) || {{}}, statsFor(name));
}}

function scoreIntentCandidate(name, raw, meta, stats) {{
  const tokens = [...new Set(intentTokens(raw))];
  const filters = structuredIntentFilters(raw);
  const miss = {{ name, score: 0, reasons: [], stats }};
  const concepts = tokens.filter(token => INTENT_CONCEPT_PRESETS.includes(token.toLowerCase()));
  const origins = tokens.filter(token => INTENT_ORIGIN_PRESETS.includes(token.toLowerCase()));
  if ((!tokens.length && !filters.length) || tokens.length !== concepts.length + origins.length) return miss;
  if (filters.some(filter => !INTENT_ORIGIN_PRESETS.includes(filter.value.toLowerCase()) ||
      !languageIntentMatches([filter.value], normalize(meta[filter.field] || '')).length)) return miss;
  if (languageIntentMatches(origins, normalize(meta.origin || '')).length !== origins.length) return miss;
  const meaning = normalize(meta.meaning || '');
  const reasons = origins.map(token => 'origine: ' + token.toLowerCase());
  reasons.push(...filters.map(filter => filter.field + ': ' + filter.value.toLowerCase()));
  for (const concept of concepts) {{
    const rule = VALUE_RULES.find(item => item.label === concept.toLowerCase());
    let ok = rule ? rule.fields.test(meaning) : false;
    if (concept === 'POPULAIRE') ok = stats[0] >= POPULAR_MIN;
    if (concept === 'RARE') ok = stats[0] > 0 && stats[0] <= RARE_MAX;
    if (concept === 'COURT') ok = displayName(name).replace(/\\s+/g, '').length <= 5;
    if (concept === 'TENDANCE') ok = stats[2] > 0;
    if (!ok) return miss;
    reasons.push('concept: ' + concept.toLowerCase());
  }}
  // Le score ordonne seulement les candidats qui satisfont TOUS les criteres.
  const score = 100 + Math.log10(Math.max(1, stats[0]));
  return {{ name, score, reasons, stats }};
}}

function runIntentQuery(raw, limit=25) {{
  const cacheKey = normalize(raw) + '|' + limit;
  if (intentCache.has(cacheKey)) return intentCache.get(cacheKey);
  const seen = new Set();
  const results = [];
  for (const rawName of NAMES) {{
    const name = canonicalName(rawName);
    if (seen.has(name)) continue;
    seen.add(name);
    const item = scoreIntentName(name, raw);
    if (item.score > 0) results.push(item);
  }}
  const matches = results
    .sort((a, b) => b.score - a.score || b.stats[0] - a.stats[0] || displayName(a.name).localeCompare(displayName(b.name)))
    .slice(0, limit);
  intentCache.set(cacheKey, matches);
  return matches;
}}

// Regression navigateur : runSearchRegressionTests(), sans modifier les donnees.
function runSearchRegressionTests() {{
  const passed = [];
  const check = (label, ok) => {{ if (!ok) throw new Error(label); passed.push(label); }};
  const names = query => runIntentQuery(query, NAMES.length).map(item => normalize(item.name));
  check('hebraique + force = Gabriel', JSON.stringify(names('hebraique + force')) === '["GABRIEL"]');
  check('arabe + populaire = Mohamed', JSON.stringify(names('arabe + populaire')) === '["MOHAMED"]');
  check('douceur sans invention', names('douceur').length === 0);
  check('pierre = Jade', JSON.stringify(names('pierre')) === '["JADE"]');
  check('pouvoir = Arnaud', JSON.stringify(names('pouvoir')) === '["ARNAUD"]');
  check('amour = Amedeo', JSON.stringify(names('amour')) === '["AMEDEO"]');
  check('nature + rare exclut Jade et Luna', names('nature + rare').length === 0);
  const candidate = (query, total, meaning='fleur', origin='arabe', name='FIXTURE') =>
    scoreIntentCandidate(name, query, {{ meaning, origin }}, [total, 0, 0]).score > 0;
  check('intersection nature rare positive', candidate('nature + rare', 1000));
  check('rare seuil superieur exclu', !candidate('nature + rare', 1001));
  check('rare sans nature exclu', !candidate('nature + rare', 10, 'universelle'));
  check('rare absent exclu', !candidate('rare', 0));
  check('populaire seuil inclus', candidate('populaire', 10000));
  check('populaire sous seuil exclu', !candidate('populaire', 9999));
  check('criteres incompatibles exclus', !candidate('rare + populaire', 10000));
  check('origine jamais sous-chaine prenom', !candidate('arabe + populaire', 20000, '', '', 'ARABELLE'));
  check('Garabed exclu', !candidate('arabe + populaire', 20000, '', 'armenien', 'GARABED'));
  for (const origin of INTENT_ORIGIN_PRESETS) {{
    check('origine supportee ' + origin, candidate(origin, 10, '', origin));
  }}
  for (const [concept, meaning] of [['douceur','douceur'],['pierre','pierre'],['pouvoir','pouvoir'],['amour','aimer']]) {{
    check('concept distinct ' + concept, candidate(concept, 10, meaning));
  }}
  check('concept non autorise exclu', !candidate('sagesse', 10, 'sagesse'));
  check('concept jamais origine', !candidate('origine:force', 10, 'force', 'force'));
  check('concepts tous requis', !candidate('force + amour', 10, 'force'));
  check('origine mot entier', !candidate('arabe', 10, '', 'nonarabe'));
  check('constructeur noms', JSON.stringify(runBuilderQuery('EMMA & GABRIEL')) === '["EMMA","GABRIEL"]');
  check('constructeur origine populaire', JSON.stringify(runBuilderQuery('arabe + populaire')) === '["MOHAMED"]');
  check('constructeur origine force', JSON.stringify(runBuilderQuery('hebraique + force')) === '["GABRIEL"]');
  check('constructeur nom inconnu sans resultat partiel', runBuilderQuery('EMMA & INCONNUXYZ').length === 0);
  check('pas de slug invente', behindNameUrl('INCONNUXYZ').includes('/names/search.php?terms='));
  check('pas de categorie nordique trompeuse', !lookupLink('culture', 'nordique').includes('href'));
  return {{ passed: passed.length, checks: passed }};
}}

let intentVisibleCount = MAX_NAMES;

function addIntentName(name) {{
  const current = parseNames(el('namesInput').value);
  if (!current.includes(name) && current.length < MAX_NAMES) current.push(name);
  el('namesInput').value = current.map(displayName).join(', ');
  if (!state.visible.includes(name)) state.visible.push(name);
  state.visibleInitialized = true;
  resetAutoPeriodIfNamesChanged(current);
  render();
}}

function applyIntentNames(names) {{
  const selected = names.slice(0, MAX_NAMES);
  el('namesInput').value = selected.map(displayName).join(', ');
  state.visible = [...selected];
  state.visibleInitialized = true;
  resetAutoPeriodIfNamesChanged(selected);
  render();
}}

function combinedIntentQuery() {{
  const concept = document.getElementById('intentConceptText');
  const origin = document.getElementById('intentOriginText');
  return [concept ? concept.value : '', origin ? origin.value : ''].map(value => value.trim()).filter(Boolean).join(' ');
}}

function renderIntentResults() {{
  const box = document.getElementById('intentResults');
  if (!box) return;
  const query = combinedIntentQuery();
  const matches = runIntentQuery(query, 36);
  if (!matches.length) {{
    box.innerHTML = '<p class="cultureMeta">Aucun resultat satisfaisant tous les criteres dans les donnees locales. Exemple : force + hebraique.</p>';
    return;
  }}
  const visibleMatches = matches.slice(0, intentVisibleCount);
  const topNames = visibleMatches.slice(0, MAX_NAMES).map(item => item.name);
  const moreButton = matches.length > visibleMatches.length ? '<button type="button" class="secondary" id="moreIntentBtn">Plus</button>' : '';
  box.innerHTML = `<div class="miniActions"><button type="button" id="applyIntentTop">Appliquer les 12 visibles</button>${{moreButton}}</div><div class="resultList">${{visibleMatches.map(item => {{
    const meta = cultureFor(item.name) || {{}};
    const why = item.reasons.length ? item.reasons.join(' · ') : cultureText(item.name);
    const originText = meta.origin ? ` · ${{escapeHtml(shortOrigin(meta.origin))}}` : '';
    return `<div class="resultItem"><div><div class="resultName">${{nameLink(item.name)}}</div><div class="resultWhy">${{escapeHtml(why)}} · total ${{item.stats[0].toLocaleString('fr-FR')}}${{originText}}</div></div><button type="button" data-add-intent="${{escapeHtml(item.name)}}">Ajouter</button><button type="button" class="secondary" data-apply-intent="${{escapeHtml(item.name)}}">Solo</button></div>`;
  }}).join('')}}</div>`;
  document.getElementById('applyIntentTop').addEventListener('click', () => applyIntentNames(topNames));
  const moreBtn = document.getElementById('moreIntentBtn');
  if (moreBtn) moreBtn.addEventListener('click', () => {{
    intentVisibleCount = Math.min(intentVisibleCount + MAX_NAMES, matches.length);
    renderIntentResults();
  }});
  box.querySelectorAll('[data-add-intent]').forEach(btn => btn.addEventListener('click', () => addIntentName(btn.getAttribute('data-add-intent'))));
  box.querySelectorAll('[data-apply-intent]').forEach(btn => btn.addEventListener('click', () => applyIntentNames([btn.getAttribute('data-apply-intent')])));
}}

function parseUniversalFile(file, callback) {{
  const reader = new FileReader();
  reader.onload = () => {{
    const text = String(reader.result || '');
    let rows = [];
    if (file.name.toLowerCase().endsWith('.json')) {{
      const parsed = JSON.parse(text);
      rows = Array.isArray(parsed) ? parsed : (Array.isArray(parsed.rows) ? parsed.rows : []);
    }} else {{
      const sep = text.includes('\\t') ? '\\t' : ',';
      const lines = text.split(/\\r?\\n/).filter(Boolean);
      const headers = (lines.shift() || '').split(sep).map(h => h.trim());
      rows = lines.slice(0, 200).map(line => {{
        const values = line.split(sep);
        return Object.fromEntries(headers.map((h, i) => [h, values[i] || '']));
      }});
    }}
    callback(rows);
  }};
  reader.readAsText(file);
}}

function csvFromObjects(rows) {{
  if (!rows.length) return '';
  const headers = [...new Set(rows.flatMap(row => Object.keys(row)))];
  const esc = value => '"' + String(value ?? '').replace(/"/g, '""') + '"';
  return [headers.join(','), ...rows.map(row => headers.map(key => esc(row[key])).join(','))].join('\\n');
}}

function selectedOntologyRows(names) {{
  return names.map(name => {{
    const meta = cultureFor(name) || {{}};
    const variants = variantsFor(name).filter(alias => alias !== canonicalName(name));
    return {{
      name,
      culture: meta.culture || 'culture non renseignee',
      origin: meta.origin || '',
      meaning: meta.meaning || '',
      variants,
      tags: nameTags(name),
      url: behindNameUrl(name)
    }};
  }});
}}

let moduleRenderKey = '';
const moduleDrafts = {{}};
function renderModules(rows, names) {{
  const box = el('modules');
  const view = el('viewSelect').value;
  const key = JSON.stringify([currentConfig(names), readStoredView()]);
  if (key === moduleRenderKey) return;
  for (const id of ['intentConceptText', 'intentOriginText', 'builderText', 'builderResult']) {{
    const input = el(id);
    if (input) moduleDrafts[id] = 'value' in input ? input.value : input.textContent;
  }}
  moduleRenderKey = key;
  box.classList.remove('moduleGrid');
  box.classList.add('moduleGrid');
  const summaries = ['year', 'decade'].includes(view) ? peakSummary(rows) : [];
  const selectedMeta = (view === 'culture' ? names : []).map(name => ({{ name, meta: cultureFor(name), stats: statsFor(name) }}));
  const sourceRows = SOURCE_CATALOG.slice(0, 12).map(src => {{
    const label = src.dataset_name || src.name || src.source_name || src.country_name || 'source';
    const country = src.country_name || src.country_code || '';
    const url = src.source_url || src.download_url || src.url || '';
    return `<p>${{url ? `<a href="${{escapeHtml(url)}}" target="_blank" rel="noopener">${{escapeHtml(label)}}</a>` : escapeHtml(label)}} <span class="cultureMeta">${{escapeHtml(country)}}</span></p>`;
  }}).join('');
  const cultureRows = selectedMeta.map(item => {{
    if (!item.meta) return `<p><strong>${{displayName(item.name)}}</strong></p>`;
    const source = item.meta.source ? ` · source ${{escapeHtml(item.meta.source)}}` : '';
    const variants = variantsFor(item.name).filter(alias => alias !== canonicalName(item.name));
    const variantLine = variants.length ? `<br><span class="cultureMeta">${{variantPopup(variants)}}</span>` : '';
    return `<p><strong>${{nameLink(item.name)}}</strong><br>${{linkedCultureText(item.name)}}<br><span class="cultureMeta">${{escapeHtml(item.meta.meaning || '')}}${{source}}</span>${{variantLine}}</p>`;
  }}).join('');
  const peakRows = summaries.length ? `<div class="peakList">${{summaries.map(item => `
    <div class="peakCard">
      <strong>${{nameLink(item.name)}}</strong>
      <a class="metricLink" href="${{DATA.meta.source_page}}" target="_blank" rel="noopener" title="Source INSEE ${{escapeHtml(displayName(item.name))}}">pic ${{item.peakCount.count.toLocaleString('fr-FR')}} en ${{item.peakCount.year}}</a>
      <span>freq max ${{item.peakFrequency.frequency.toFixed(2)}} · meilleur rang ${{item.bestRank ? item.bestRank.rank : 'ND'}}</span>
    </div>
  `).join('')}}</div>` : '';
  const topRows = (QUALITY.top_2025 || []).slice(0, 10).map(([name, count], index) => `<p>${{index + 1}}. ${{displayName(name)}} <span class="cultureMeta">${{count.toLocaleString('fr-FR')}} naissances 2025</span></p>`).join('');
  const qualityHtml = `<p>Periode: ${{QUALITY.min_year}}-${{QUALITY.max_year}} · ${{QUALITY.year_count}} annees</p><p>Sexes: ${{(QUALITY.sex_values || []).join(', ')}}</p><p>Lignes embarquees: ${{DATA.meta.row_count.toLocaleString('fr-FR')}} · prenoms: ${{DATA.meta.name_count.toLocaleString('fr-FR')}}</p><p class="cultureMeta">${{escapeHtml(QUALITY.limits || '')}}</p>`;
  const config = escapeHtml(JSON.stringify(currentConfig(names), null, 2));
  const saved = readStoredView();
  const savedHtml = saved ? `<p><strong>${{escapeHtml(saved.name || 'Vue locale')}}</strong><br><span class="cultureMeta">sauvee: ${{escapeHtml(saved.saved_at || 'date inconnue')}}</span></p><textarea readonly>${{escapeHtml(JSON.stringify(saved, null, 2))}}</textarea>` : '<p>Aucune vue sauvegardee dans ce navigateur.</p>';
  const ontologyRows = (view === 'ontology' ? selectedOntologyRows(names) : []).map(row => `
    <tr>
      <td>${{nameLink(row.name)}}</td>
      <td>${{lookupLink('culture', row.culture, shortCulture(row.culture))}}</td>
      <td>${{lookupLink('origin', row.origin, shortOrigin(row.origin))}}</td>
      <td>${{row.variants.length ? variantPopup(row.variants) : '<span class="cultureMeta">-</span>'}}</td>
      <td><div class="tagList">${{row.tags.slice(0, 6).map(tag => `<span class="tag" title="${{escapeHtml(tag)}}">${{escapeHtml(tag)}}</span>`).join('')}}</div></td>
    </tr>
  `).join('');
  const ontologyHtml = `<table><thead><tr><th>Prenom</th><th>Culture</th><th>Origine</th><th>Variantes</th><th>Tags</th></tr></thead><tbody>${{ontologyRows || '<tr><td colspan="5">Aucun prenom selectionne.</td></tr>'}}</tbody></table>`;
  const importHtml = `<p class="cultureMeta">Apercu uniquement : lit CSV/TSV/JSON ; mapping et integration non appliques. L'integration persistante multi-pays demande la version Streamlit/Python.</p><input id="importFile" type="file" accept=".csv,.tsv,.json,.txt"><div class="miniActions"><select id="parserPreset" disabled title="Preparation"><option>CSV prenom,annee,sexe,count</option><option>TSV</option><option>JSON rows</option></select></div><div id="importPreview" class="cultureMeta"></div>`;
  const geographyHtml = `<p>Geographie en preparation.</p><p class="cultureMeta">Dataset embarque actuel: national uniquement. Regions/departements seront actifs apres import d'un fichier avec <code>geographic_level</code> et <code>geographic_code</code>.</p><table><thead><tr><th>Niveau</th><th>Etat</th><th>Action</th></tr></thead><tbody><tr><td>National</td><td>Disponible</td><td>courbes actuelles</td></tr><tr><td>Region</td><td>Donnees absentes</td><td>Importer dataset regional</td></tr><tr><td>Departement</td><td>Donnees absentes</td><td>Importer dataset departemental</td></tr></tbody></table>`;
  const mapHtml = `<p>Carte en preparation.</p><p class="cultureMeta">Aucun GeoJSON ni donnees territoriales embarques. Apres import region/departement, cette vue devra rendre un choroplethe.</p>`;
  const blockHtml = `<p>Pays actif: France · niveau: national · source: INSEE.</p><p class="cultureMeta">Comparaison pays/blocs disponible quand plusieurs pays sont importes avec une periode commune.</p><table><thead><tr><th>Bloc</th><th>Methode</th><th>Etat</th></tr></thead><tbody><tr><td>Europe</td><td>moyenne pays / frequence ponderee</td><td>en attente autres pays</td></tr><tr><td>Francophonie</td><td>periode commune</td><td>en attente imports</td></tr></tbody></table>`;
  const queryDefault = escapeHtml(JSON.stringify({{schema_version:'1.0', operator:'OR', conditions:[{{field:'first_name', operator:'contains', value:'lou'}}, {{field:'culture', operator:'contains', value:'arabe'}}]}}, null, 2));
  const intentConceptDefault = 'populaire';
  const conceptButtons = INTENT_CONCEPT_PRESETS.map(value => `<button type="button" class="secondary" data-intent-concept="${{escapeHtml(value)}}">${{escapeHtml(value)}}</button>`).join('');
  const originButtons = INTENT_ORIGIN_PRESETS.map(value => `<button type="button" class="secondary" data-intent-origin="${{escapeHtml(value)}}">${{escapeHtml(value)}}</button>`).join('');
  const intentPanel = `
      <details class="module" data-module="intent"><summary>Recherche par intention <span class="alphaBadge">(alpha)</span></summary>
        <div class="intentSearch">
          <div><label for="intentConceptText">Concepts</label><input id="intentConceptText" value="${{escapeHtml(intentConceptDefault)}}" placeholder="force, douceur, rare"></div>
          <div><label for="intentOriginText">Origines</label><input id="intentOriginText" value="" placeholder="arabe, germanique, latin"></div>
          <button type="button" id="intentBtn">Chercher</button>
          <button type="button" class="secondary" id="behindAdvancedIntentBtn" title="Recherche textuelle Behind the Name ; les seuils locaux ne sont pas transferes">Recherche externe (&#8599;)</button>
        </div>
        <div class="intentGroups">
          <div class="intentGroup"><strong>Concepts</strong><div class="presetRow">${{conceptButtons}}</div></div>
          <div class="intentGroup"><strong>Origines</strong><div class="presetRow">${{originButtons}}</div></div>
        </div>
        <p class="cultureMeta">Tous les criteres sont requis. Rare : 1 a 1 000 naissances ; populaire : au moins 10 000, cumul France 1900-2025, variantes regroupees. Sens/origines : dictionnaire local limite ; absence de resultat possible.</p>
        <div id="intentResults" class="cultureMeta"></div>
      </details>
      <details class="module" data-module="builder"><summary>Constructeur <span class="alphaBadge">(alpha)</span></summary>
        <p class="cultureMeta">Accepte "EMMA &amp; GABRIEL" (deux prenoms), "arabe + populaire" ou "hebraique + force" (origine + concept).</p>
        <div class="intentSearch">
          <div><label for="builderText">Requete</label><input id="builderText" value="EMMA &amp; GABRIEL" placeholder="EMMA &amp; GABRIEL"></div>
          <button type="button" id="builderBtn">Construire</button>
        </div>
        <p id="builderResult" class="cultureMeta" role="status"></p>
      </details>
    `;
  const panels = {{
    year: `
      ${{intentPanel}}
      <details class="module" data-module="peaks"><summary>Resume des pics <span class="alphaBadge">(alpha)</span></summary>${{peakRows || '<p>Aucune donnee visible.</p>'}}</details>
    `,
    decade: `
      <details class="module" data-module="decade_reading" open><summary>Lecture par decennie</summary><p>Les barres additionnent les valeurs par tranche de dix ans sur les prenoms visibles.</p></details>
      <details class="module" data-module="peaks"><summary>Pics et lecture</summary>${{peakRows || '<p>Aucune donnee visible.</p>'}}</details>
    `,
    culture: `
      ${{intentPanel}}
      <details class="module" data-module="culture_selection" open><summary>Culture / origine selection</summary>${{cultureRows || '<p>Aucun prenom.</p>'}}</details>
      <details class="module" data-module="tags"><summary>Systeme de tags</summary><p>Tags proposes: origine, culture, tradition, variante, commun, progression, mixte F/M, source verifiee, a verifier.</p></details>
      <details class="module" data-module="boolean_query"><summary>Requete booleenne</summary><textarea id="booleanText">${{queryDefault}}</textarea><div class="miniActions"><button type="button" id="applyBooleanBtn">Appliquer aux prenoms</button></div><p id="booleanResult" class="cultureMeta"></p></details>
    `,
    geography: `
      <details class="module" data-module="geography" open><summary>Comparaison geographique</summary>${{geographyHtml}}</details>
      <details class="module" data-module="geography_import"><summary>Activer regions/departements</summary>${{importHtml}}</details>
    `,
    map: `
      <details class="module" data-module="map" open><summary>Carte</summary>${{mapHtml}}</details>
      <details class="module" data-module="map_import"><summary>Importer contours/donnees</summary>${{importHtml}}</details>
    `,
    blocks: `
      <details class="module" data-module="blocks" open><summary>Pays et blocs</summary>${{blockHtml}}</details>
      <details class="module" data-module="blocks_sources"><summary>Sources pays</summary>${{sourceRows || '<p>Aucune source externe.</p>'}}</details>
    `,
    import: `
      <details class="module" data-module="import" open><summary>Datasets importes</summary>${{importHtml}}</details>
      <details class="module" data-module="mapping"><summary>Mapping universel attendu</summary><p>Colonnes: prenom, annee, sexe, count, pays, niveau geographique, code geographique, source.</p></details>
    `,
    saved: `
      <details class="module" data-module="saved" open><summary>Vues sauvegardees</summary>${{savedHtml}}<div class="miniActions"><button type="button" id="saveViewPanelBtn">Sauver vue</button><button type="button" class="secondary" id="loadViewPanelBtn">Charger vue</button><button type="button" class="secondary" id="exportViewPanelBtn">Exporter JSON</button></div></details>
      <details class="module" data-module="config"><summary>Config courante JSON</summary><textarea id="configText">${{config}}</textarea><div class="miniActions"><button type="button" id="downloadConfigBtn">Telecharger JSON</button><button type="button" class="secondary" id="applyConfigBtn">Appliquer JSON</button></div></details>
    `,
    ontology: `
      <details class="module" data-module="ontology" open><summary>Ontologie des prenoms</summary>${{ontologyHtml}}</details>
      <details class="module" data-module="ontology_sources"><summary>Sources externes</summary><p>Behind the Name, Wikidata/Wiktionnaire en verification documentaire. Les liens (↗) ouvrent les sources.</p></details>
    `,
    sources: `
      <details class="module" data-module="sources" open><summary>Sources</summary>${{sourceRows || `<p><a href="${{DATA.meta.source_page}}" target="_blank" rel="noopener">${{DATA.meta.source_name}}</a></p>`}}<div class="miniActions"><button type="button" id="downloadSourcesCsvBtn">Sources CSV</button><button type="button" class="secondary" id="downloadSourcesJsonBtn">Sources JSON</button></div></details>
      <details class="module" data-module="config"><summary>Config JSON</summary><textarea id="configText">${{config}}</textarea><div class="miniActions"><button type="button" id="downloadConfigBtn">Telecharger JSON</button><button type="button" class="secondary" id="applyConfigBtn">Appliquer JSON</button></div></details>
    `,
    quality: `
      <details class="module" data-module="quality" open><summary>Qualite</summary>${{qualityHtml}}</details>
      <details class="module" data-module="top_2025"><summary>Top 2025</summary>${{topRows}}</details>
    `
  }};
  box.innerHTML = panels[view] || panels.year;
  for (const [id, value] of Object.entries(moduleDrafts)) {{
    const input = el(id);
    if (input) {{ if ('value' in input) input.value = value; else input.textContent = value; }}
  }}
  wireModuleState();
  const downloadBtn = document.getElementById('downloadConfigBtn');
  if (downloadBtn) downloadBtn.addEventListener('click', () => downloadText('config-prenoms.json', JSON.stringify(currentConfig(names), null, 2)));
  const downloadSourcesCsvBtn = document.getElementById('downloadSourcesCsvBtn');
  if (downloadSourcesCsvBtn) downloadSourcesCsvBtn.addEventListener('click', () => downloadText('sources-onoma.csv', csvFromObjects(SOURCE_CATALOG), 'text/csv'));
  const downloadSourcesJsonBtn = document.getElementById('downloadSourcesJsonBtn');
  if (downloadSourcesJsonBtn) downloadSourcesJsonBtn.addEventListener('click', () => downloadText('sources-onoma.json', JSON.stringify(SOURCE_CATALOG, null, 2)));
  const saveViewPanelBtn = document.getElementById('saveViewPanelBtn');
  if (saveViewPanelBtn) saveViewPanelBtn.addEventListener('click', () => {{ persistView('sauvee'); renderModules(rows, names); }});
  const loadViewPanelBtn = document.getElementById('loadViewPanelBtn');
  if (loadViewPanelBtn) loadViewPanelBtn.addEventListener('click', restoreStoredView);
  const exportViewPanelBtn = document.getElementById('exportViewPanelBtn');
  if (exportViewPanelBtn) exportViewPanelBtn.addEventListener('click', () => downloadText('vue-onoma.json', JSON.stringify(storedViewPayload(names), null, 2)));
  const applyConfigBtn = document.getElementById('applyConfigBtn');
  if (applyConfigBtn) applyConfigBtn.addEventListener('click', () => {{
    try {{ applyConfigPayload(el('configText').value); }}
    catch (error) {{ el('urlState').textContent = 'JSON invalide'; }}
  }});
  const applyBooleanBtn = document.getElementById('applyBooleanBtn');
  if (applyBooleanBtn) applyBooleanBtn.addEventListener('click', () => {{
    try {{
      const matches = runBooleanNameQuery(el('booleanText').value);
      el('booleanResult').textContent = matches.length ? matches.map(displayName).join(', ') : 'Aucun resultat';
      if (matches.length) {{
        el('namesInput').value = matches.map(displayName).join(', ');
        state.visible = [...matches];
        state.visibleInitialized = true;
        resetAutoPeriodIfNamesChanged(matches);
        render();
      }}
    }} catch (error) {{
      el('booleanResult').textContent = 'Requete JSON invalide';
    }}
  }});
  const intentBtn = document.getElementById('intentBtn');
  const conceptInput = document.getElementById('intentConceptText');
  const originInput = document.getElementById('intentOriginText');
  const intentInputs = [conceptInput, originInput].filter(Boolean);
  if (intentBtn) intentBtn.addEventListener('click', renderIntentResults);
  const bhIntentBtn = document.getElementById('behindAdvancedIntentBtn');
  if (bhIntentBtn) bhIntentBtn.addEventListener('click', () => openBehindAdvanced(combinedIntentQuery()));
  const builderBtn = document.getElementById('builderBtn');
  const builderText = document.getElementById('builderText');
  const runBuilder = () => {{
    const matches = runBuilderQuery(builderText.value);
    const result = document.getElementById('builderResult');
    if (!matches.length) {{ result.textContent = 'Aucun resultat.'; return; }}
    const query = builderText.value;
    applyIntentNames(matches);
    el('builderText').value = query;
    el('builderResult').textContent = matches.map(displayName).join(', ');
    el('builderResult').closest('details').open = true;
  }};
  if (builderBtn) builderBtn.addEventListener('click', runBuilder);
  if (builderText) builderText.addEventListener('keydown', event => {{
    if (event.key === 'Enter') {{ event.preventDefault(); runBuilder(); }}
  }});
  intentInputs.forEach(input => {{
    input.addEventListener('keydown', event => {{
      if (event.key === 'Enter') {{ event.preventDefault(); intentVisibleCount = MAX_NAMES; renderIntentResults(); }}
    }});
    input.addEventListener('input', () => {{ intentVisibleCount = MAX_NAMES; }});
  }});
  document.querySelectorAll('[data-intent-concept]').forEach(btn => btn.addEventListener('click', () => {{
    el('intentConceptText').value = btn.getAttribute('data-intent-concept');
    intentVisibleCount = MAX_NAMES;
    renderIntentResults();
  }}));
  document.querySelectorAll('[data-intent-origin]').forEach(btn => btn.addEventListener('click', () => {{
    el('intentOriginText').value = btn.getAttribute('data-intent-origin');
    intentVisibleCount = MAX_NAMES;
    renderIntentResults();
  }}));
  if (intentInputs.length) renderIntentResults();
  const importFile = document.getElementById('importFile');
  if (importFile) importFile.addEventListener('change', () => {{
    const file = importFile.files && importFile.files[0];
    if (!file) return;
    parseUniversalFile(file, rows => {{
      const preview = document.getElementById('importPreview');
      const columns = rows[0] ? Object.keys(rows[0]) : [];
      preview.innerHTML = `<p>${{rows.length}} lignes lues en apercu · colonnes: ${{columns.map(escapeHtml).join(', ')}}</p><p>Mapping attendu: prenom, annee, sexe, count, pays, source.</p>`;
    }});
  }});
}}

function render() {{
  populateOriginSelects();
  syncOriginPair();
  syncSexButtons();
  syncPeriodFromInputs();
  document.querySelector('.controls').classList.toggle('showCulture', el('viewSelect').value === 'culture');
  let names = parseNames(el('namesInput').value);
  resetAutoPeriodIfNamesChanged(names);
  el('namesInput').value = names.map(displayName).join(', ');
  renderVisibility(names);
  let rows = selectedRows(names);
  if (!rows.length && names.length) {{
    const repaired = repairEmptyGraph(names);
    if (repaired.join('|') !== names.join('|')) {{
      names = repaired;
      renderVisibility(names);
    }}
    rows = selectedRows(names);
  }}
  writeState(names);
  el('measureHelp').textContent = (el('measureSelect').value === 'rank' || el('measureSelect').value === 'totalRank')
    ? 'Rang: 1 = prenom le plus donne. Axe inverse; echelle log auto si ecarts trop grands.'
    : '';
  draw(rows, names);
  renderCultureTop(rows);
  renderCultureCompare();
  renderModules(rows, names);
  renderTable(rows);
}}

el('suggestInput').addEventListener('input', updateSuggestions);
el('addBtn').addEventListener('click', addSuggested);
el('suggestInput').addEventListener('keydown', e => {{ if (e.key === 'Enter') {{ e.preventDefault(); addSuggested(); }} }});
el('behindAdvancedBtn').addEventListener('click', () => openBehindAdvanced());
document.querySelectorAll('th[data-sort]').forEach(th => th.addEventListener('click', () => {{
  const key = th.dataset.sort;
  state.tableSort = state.tableSort.key === key ? {{ key, dir: state.tableSort.dir === 'asc' ? 'desc' : 'asc' }} : {{ key, dir: 'asc' }};
  renderTable(lastRows);
}}));
document.querySelectorAll('.sexBtn').forEach(btn => btn.addEventListener('click', () => {{
  el('sexSelect').value = btn.getAttribute('data-sex');
  render();
}}));
el('namesInput').addEventListener('change', render);
['sexSelect','measureSelect','viewSelect'].forEach(id => el(id).addEventListener('change', render));
['fromInput','toInput'].forEach(id => el(id).addEventListener('change', () => {{
  state.autoPeriod = false;
  state.autoPeriodNamesKey = '';
  render();
}}));
['fromRange','toRange'].forEach(id => {{
  el(id).addEventListener('input', () => {{
    state.autoPeriod = false;
    state.autoPeriodNamesKey = '';
    syncPeriodFromRanges(id);
    scheduleChartRender();
  }});
  el(id).addEventListener('change', () => {{
    syncPeriodFromRanges(id);
    render();
  }});
}});
['originASelect','originBSelect'].forEach(id => el(id).addEventListener('change', () => {{ syncOriginPair(id); render(); }}));
el('copyUrlBtn').addEventListener('click', async () => {{
  const input = el('shareUrl');
  input.value = shareValue();
  input.focus();
  input.select();
  try {{
    if (navigator.clipboard && window.isSecureContext) {{
      await navigator.clipboard.writeText(shareValue());
      el('urlState').textContent = 'URL copiee';
      return;
    }}
    const ok = document.execCommand && document.execCommand('copy');
    el('urlState').textContent = ok ? 'URL copiee' : 'URL selectionnee: Ctrl+C / Cmd+C';
  }} catch (error) {{
    el('urlState').textContent = 'URL selectionnee: Ctrl+C / Cmd+C';
  }}
}});
el('pngBtn').addEventListener('click', () => {{
  const canvas = el('chart');
  const a = document.createElement('a');
  a.download = 'prenom-explorer-graphique.png';
  a.href = canvas.toDataURL('image/png');
  a.click();
}});
el('pdfBtn').addEventListener('click', () => window.print());
el('saveViewBtn').addEventListener('click', () => persistView('sauvee'));
el('loadViewBtn').addEventListener('click', restoreStoredView);
el('openModulesBtn').addEventListener('click', () => setAllModules(true));
el('closeModulesBtn').addEventListener('click', () => setAllModules(false));
el('chart').addEventListener('mousemove', showTooltip);
document.querySelector('.chartWrap').addEventListener('mouseleave', () => el('tooltip').style.display = 'none');
window.addEventListener('resize', scheduleChartRender);
readState();
try {{ state.moduleOpen = JSON.parse(localStorage.getItem(VIEW_STORE_KEY + '.modules') || '{{}}'); }} catch (error) {{}}
render();
</script>
</body>
</html>
"""


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = build_payload()
    rendered = render_html(payload)
    OUT_PATH.write_text(rendered, encoding="utf-8")
    STANDALONE_PATH.write_text(rendered, encoding="utf-8")
    print(OUT_PATH)
    print(STANDALONE_PATH)
    print(f"{OUT_PATH.stat().st_size / 1024 / 1024:.1f} MB")
    print(f"{payload['meta']['row_count']} rows, {payload['meta']['name_count']} names")


if __name__ == "__main__":
    main()
