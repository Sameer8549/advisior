"""Export all TODO-VERIFY items across backend/app/data/*.json as a review pack JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config import get_settings
from app.services.expert_review import (
    build_export_pack,
    merge_review_state,
    scan_todo_verify_items,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", default=str(REPO_ROOT / "docs" / "review_pack_export.json")
    )
    args = parser.parse_args()

    settings = get_settings()
    items = merge_review_state(scan_todo_verify_items(), {})
    pack = build_export_pack(rules_version=settings.RULES_VERSION, merged_items=items)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Exported {pack['summary']['total']} TODO-VERIFY items to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
