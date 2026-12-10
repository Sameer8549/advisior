"""Export anonymous SQLite application data cleanly to guard against ephemeral disk resets."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.services.storage import SQLiteStorageAdapter


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export anonymous Advisior SQLite data to JSON."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "backend" / "app" / "data" / "storage_export.json",
        help="Destination JSON path",
    )
    args = parser.parse_args()

    settings = Settings()
    adapter = SQLiteStorageAdapter(settings)
    payload = adapter.export_all()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"Exported {len(payload['saved_fields'])} fields, "
        f"{len(payload['feedback'])} feedback rows, "
        f"{len(payload['push_subscriptions_redacted'])} push subs -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
