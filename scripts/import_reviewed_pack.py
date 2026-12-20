"""Apply an approved/edited expert review pack back to backend/app/data/*.json safely.

Usage:
    backend/.venv/Scripts/python.exe scripts/import_reviewed_pack.py --input reviewed.json --dry-run
    backend/.venv/Scripts/python.exe scripts/import_reviewed_pack.py --input reviewed.json --apply
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "backend" / "app" / "data"
CHANGELOG_PATH = REPO_ROOT / "docs" / "RULES_CHANGELOG.md"
_SEG_RE = re.compile(r"([^\.\[\]]+)|\[(\d+)\]")


def _resolve_target(root: Any, json_path: str) -> Any:
    cur = root
    if json_path == "$":
        return cur
    for match in _SEG_RE.finditer(json_path):
        key, idx = match.group(1), match.group(2)
        if key is not None:
            cur = cur[key]
        elif idx is not None:
            cur = cur[int(idx)]
    return cur


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input", required=True, help="Path to exported reviewed JSON pack."
    )
    parser.add_argument(
        "--apply", action="store_true", help="Write changes to data files."
    )
    parser.add_argument(
        "--new-version", default="", help="Optional new rules_version label."
    )
    args = parser.parse_args()

    pack = json.loads(Path(args.input).read_text(encoding="utf-8"))
    items = pack.get("items") or []
    actionable = [i for i in items if i.get("status") in {"approved", "edited"}]
    if not actionable:
        print("No approved or edited items found in pack; nothing to import.")
        return 0

    by_file: dict[str, list[dict[str, Any]]] = {}
    for item in actionable:
        by_file.setdefault(str(item["file"]), []).append(item)

    applied_count = 0
    for filename, entries in sorted(by_file.items()):
        path = DATA_DIR / filename
        if not path.is_file():
            print(f"SKIP missing file: {filename}")
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        for entry in entries:
            target = _resolve_target(doc, str(entry["json_path"]))
            if not isinstance(target, dict):
                continue
            if entry["status"] == "edited" and isinstance(
                entry.get("proposed_value"), dict
            ):
                for k, v in entry["proposed_value"].items():
                    target[k] = v
            target["verification"] = "VERIFIED"
            target["reviewed_by"] = entry.get("reviewer_name", "")
            target["reviewed_institution"] = entry.get("institution", "")
            target["reviewed_at"] = (
                entry.get("updated_at") or datetime.now(UTC).isoformat()
            )
            applied_count += 1
        if args.apply:
            path.write_text(
                json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

    mode = "APPLIED" if args.apply else "DRY-RUN"
    print(f"{mode}: {applied_count} item(s) across {len(by_file)} file(s).")
    if args.apply and applied_count > 0 and CHANGELOG_PATH.is_file():
        stamp = datetime.now(UTC).strftime("%Y-%m-%d")
        ver = (
            args.new_version.strip()
            or f"{pack.get('rules_version', 'unversioned')}-reviewed-{stamp}"
        )
        entry_md = (
            f"\n## `{ver}` — {stamp}\n"
            f"- Imported `{applied_count}` verified/edited item(s) from `{Path(args.input).name}`.\n"
        )
        with CHANGELOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(entry_md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
