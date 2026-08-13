from __future__ import annotations

import json
from pathlib import Path

from .config import SAVED_VIEWS_DIR
from .mapping import slugify
from .models import SavedView, utc_now


def view_path(view_id: str) -> Path:
    return SAVED_VIEWS_DIR / f"{slugify(view_id)}.json"


def save_view(view: SavedView | dict) -> Path:
    data = view.to_dict() if isinstance(view, SavedView) else dict(view)
    data["updated_at"] = utc_now()
    path = view_path(data["view_id"])
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_view(view_id: str) -> dict:
    return json.loads(view_path(view_id).read_text(encoding="utf-8"))


def list_views() -> list[dict]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(SAVED_VIEWS_DIR.glob("*.json"))]


def duplicate_view(view_id: str, new_name: str) -> dict:
    data = load_view(view_id)
    data["view_id"] = f"{data['view_id']}-copy"
    data["name"] = new_name
    data["created_at"] = utc_now()
    save_view(data)
    return data


def delete_view(view_id: str) -> None:
    path = view_path(view_id)
    if path.exists():
        path.unlink()


def missing_datasets(view: dict, available_dataset_ids: set[str]) -> list[str]:
    return [dataset_id for dataset_id in view.get("dataset_ids", []) if dataset_id not in available_dataset_ids]

