"""Expert review pack scanner, audit logger & sign-off helpers for TODO-VERIFY items."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config import DATA_DIR

REVIEW_DATA_FILES = (
    "crops.json",
    "reasons.json",
    "schemes.json",
    "msp.json",
    "msp_history.json",
    "soil_test_thresholds.json",
    "soil_profiles.json",
    "soil_type_mapping.json",
    "cost_of_cultivation.json",
    "day_advice.json",
    "wpi_india.json",
)


def _make_item_id(filename: str, json_path: str) -> str:
    digest = hashlib.sha256(f"{filename}:{json_path}".encode()).hexdigest()[:12]
    stem = Path(filename).stem
    return f"{stem}_{digest}"


def _walk_todo_verify(
    node: Any,
    *,
    filename: str,
    json_path: str,
    out: list[dict[str, Any]],
) -> None:
    if isinstance(node, dict):
        if str(node.get("verification") or "").strip().upper() == "TODO-VERIFY":
            value_preview = {
                k: v
                for k, v in node.items()
                if k not in {"verification", "source", "source_url", "notes"}
            }
            out.append(
                {
                    "item_id": _make_item_id(filename, json_path or "$"),
                    "file": filename,
                    "json_path": json_path or "$",
                    "category": Path(filename).stem,
                    "current_value": value_preview,
                    "source": str(node.get("source") or node.get("source_url") or ""),
                    "verification": "TODO-VERIFY",
                }
            )
            return
        for k, v in node.items():
            child_path = f"{json_path}.{k}" if json_path else str(k)
            _walk_todo_verify(v, filename=filename, json_path=child_path, out=out)
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _walk_todo_verify(item, filename=filename, json_path=f"{json_path}[{idx}]", out=out)


def scan_todo_verify_items(data_dir: Path | None = None) -> list[dict[str, Any]]:
    """Scan versioned JSON data files for every object marked verification='TODO-VERIFY'."""
    root = data_dir or DATA_DIR
    items: list[dict[str, Any]] = []
    for filename in REVIEW_DATA_FILES:
        path = root / filename
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        _walk_todo_verify(payload, filename=filename, json_path="", out=items)
    return items


def merge_review_state(
    scanned: list[dict[str, Any]],
    persisted_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Merge live scanned TODO-VERIFY items with persisted reviewer decisions/notes."""
    merged: list[dict[str, Any]] = []
    for item in scanned:
        saved = persisted_by_id.get(item["item_id"])
        if saved:
            merged.append(
                {
                    **item,
                    "status": saved["status"],
                    "proposed_value": saved.get("proposed_value"),
                    "reviewer_name": saved.get("reviewer_name", ""),
                    "institution": saved.get("institution", ""),
                    "notes": saved.get("notes", ""),
                    "updated_at": saved.get("updated_at", ""),
                }
            )
        else:
            merged.append(
                {
                    **item,
                    "status": "pending",
                    "proposed_value": None,
                    "reviewer_name": "",
                    "institution": "",
                    "notes": "",
                    "updated_at": "",
                }
            )
    return merged


def build_export_pack(
    *,
    rules_version: str,
    merged_items: list[dict[str, Any]],
    signoff: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble downloadable reviewed pack JSON consumed by scripts/import_reviewed_pack.py."""
    counts = {"pending": 0, "approved": 0, "edited": 0, "rejected": 0}
    for item in merged_items:
        st = str(item.get("status") or "pending")
        counts[st] = counts.get(st, 0) + 1
    return {
        "schema_version": "1.0.0",
        "exported_at": datetime.now(UTC).isoformat(),
        "rules_version": rules_version,
        "summary": {"total": len(merged_items), **counts},
        "signoff": signoff,
        "items": merged_items,
    }
