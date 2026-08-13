from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import polars as pl
import pandas as pd

ENCODINGS = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]
DELIMITERS = [",", ";", "\t", "|"]


@dataclass
class DetectionResult:
    file_format: str
    delimiter: str | None
    encoding: str | None
    has_header: bool
    decimal_separator: str
    thousands_separator: str | None
    columns: list[str]
    dtypes: dict[str, str]


def detect_encoding(path: Path) -> str:
    sample = path.read_bytes()[:8192]
    for encoding in ENCODINGS:
        try:
            sample.decode(encoding)
            return encoding
        except UnicodeDecodeError:
            continue
    return "latin-1"


def detect_delimiter(path: Path, encoding: str) -> str:
    text = path.read_text(encoding=encoding, errors="replace")[:8192]
    try:
        dialect = csv.Sniffer().sniff(text, delimiters=DELIMITERS)
        return dialect.delimiter
    except csv.Error:
        counts = {sep: text.count(sep) for sep in DELIMITERS}
        return max(counts, key=counts.get)


def detect_decimal(text: str) -> tuple[str, str | None]:
    comma_decimal = sum(1 for token in text.split() if "," in token and token.replace(",", "", 1).isdigit())
    dot_decimal = sum(1 for token in text.split() if "." in token and token.replace(".", "", 1).isdigit())
    return (",", ".") if comma_decimal > dot_decimal else (".", ",")


def read_dataset(path: str | Path, sheet_name: str | int | None = None, header_row: int = 0) -> tuple[pl.DataFrame, DetectionResult]:
    path = Path(path)
    suffix = path.suffix.lower().lstrip(".")
    file_format = "tsv" if suffix == "tsv" else suffix
    encoding = detect_encoding(path) if suffix in {"csv", "tsv", "txt", "json", "ndjson"} else None
    delimiter = "\t" if suffix == "tsv" else None
    decimal, thousands = ".", None

    if suffix in {"csv", "tsv", "txt"}:
        delimiter = delimiter or detect_delimiter(path, encoding or "utf-8")
        sample = path.read_text(encoding=encoding or "utf-8", errors="replace")[:8192]
        decimal, thousands = detect_decimal(sample)
        df = pl.read_csv(path, separator=delimiter, encoding=encoding or "utf8", infer_schema=False)
        file_format = "tsv" if delimiter == "\t" else "csv"
    elif suffix in {"json", "ndjson"}:
        text = path.read_text(encoding=encoding or "utf-8")
        rows: list[dict[str, Any]]
        if "\n" in text.strip() and not text.lstrip().startswith("["):
            rows = [json.loads(line) for line in text.splitlines() if line.strip()]
            file_format = "ndjson"
        else:
            loaded = json.loads(text)
            rows = loaded if isinstance(loaded, list) else loaded.get("data", [])
            file_format = "json"
        df = pl.DataFrame(rows)
    elif suffix == "xlsx":
        pdf = pd.read_excel(path, sheet_name=0 if sheet_name is None else sheet_name, header=header_row, engine="openpyxl", dtype=str)
        df = pl.from_pandas(pdf)
        file_format = "xlsx"
    elif suffix == "parquet":
        df = pl.read_parquet(path)
        file_format = "parquet"
    else:
        raise ValueError(f"Format non pris en charge: {suffix}")

    detection = DetectionResult(
        file_format=file_format,
        delimiter=delimiter,
        encoding=encoding,
        has_header=True,
        decimal_separator=decimal,
        thousands_separator=thousands,
        columns=df.columns,
        dtypes={name: str(dtype) for name, dtype in zip(df.columns, df.dtypes, strict=False)},
    )
    return df, detection


def preview(path: str | Path, rows: int = 30) -> pl.DataFrame:
    df, _ = read_dataset(path)
    return df.head(rows)
