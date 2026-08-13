from __future__ import annotations

import json
from pathlib import Path

from .config import METADATA_DIR
from .models import DatasetMeta

REGISTRY_PATH = METADATA_DIR / "dataset_registry.json"


class DatasetRegistry:
    def __init__(self, path: Path = REGISTRY_PATH):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> list[dict]:
        if not self.path.exists():
            return []
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, rows: list[dict]) -> None:
        self.path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    def upsert(self, meta: DatasetMeta) -> None:
        rows = [row for row in self.load() if row["dataset_id"] != meta.dataset_id]
        rows.append(meta.to_dict())
        self.save(sorted(rows, key=lambda r: r["dataset_id"]))

    def get(self, dataset_id: str) -> dict | None:
        return next((row for row in self.load() if row["dataset_id"] == dataset_id), None)

    def active(self) -> list[dict]:
        return [row for row in self.load() if row.get("status") in {"validated", "active"}]

    def delete(self, dataset_id: str) -> None:
        self.save([row for row in self.load() if row["dataset_id"] != dataset_id])

