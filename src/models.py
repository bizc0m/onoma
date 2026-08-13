from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

DatasetStatus = Literal["imported", "validated", "active", "error", "archived"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class DatasetMeta:
    dataset_id: str
    dataset_name: str
    country_code: str
    country_name: str
    institution: str = ""
    source_url: str = ""
    download_url: str = ""
    local_path: str = ""
    file_format: str = ""
    delimiter: str | None = None
    encoding: str | None = None
    period_start: int | None = None
    period_end: int | None = None
    geographic_level: str = "national"
    language: str = "fr"
    privacy_threshold: int | None = None
    rounding_rule: str | None = None
    row_count: int = 0
    status: DatasetStatus = "imported"
    validation_summary: str = ""
    imported_at: str = field(default_factory=utc_now)
    last_verified: str | None = None
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class QueryFilters:
    dataset_ids: list[str] | None = None
    names: list[str] | None = None
    sex: str | None = None
    year_start: int | None = None
    year_end: int | None = None
    decades: list[int] | None = None
    geographic_level: str | None = None
    geographic_codes: list[str] | None = None
    country_codes: list[str] | None = None
    country_blocks: list[str] | None = None
    measure: str = "count"
    aggregation: str = "sum"
    include_missing: bool = False
    group_variants: bool = False
    boolean_query: dict[str, Any] | None = None
    limit: int = 1000
    offset: int = 0
    sort: str = "year"


@dataclass
class SavedView:
    name: str
    description: str = ""
    view_id: str = field(default_factory=lambda: str(uuid4()))
    schema_version: str = "1.0"
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    dataset_ids: list[str] = field(default_factory=list)
    country_codes: list[str] = field(default_factory=list)
    country_blocks: list[str] = field(default_factory=list)
    region_codes: list[str] = field(default_factory=list)
    geographic_codes: list[str] = field(default_factory=list)
    geographic_level: str | None = None
    names: list[str] = field(default_factory=list)
    group_variants: bool = False
    sex: str | None = None
    year_start: int | None = None
    year_end: int | None = None
    decades: list[int] = field(default_factory=list)
    measure: str = "count"
    aggregation_method: str = "sum"
    boolean_query: dict[str, Any] | None = None
    chart_type: str = "line"
    chart_options: dict[str, Any] = field(default_factory=dict)
    map_options: dict[str, Any] = field(default_factory=dict)
    display_options: dict[str, Any] = field(default_factory=dict)
    comparability_snapshot: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        self.updated_at = utc_now()
        return asdict(self)

