"""Repository license guard for Advisior (Crop Advisor).

Checks:
1. /LICENSE exists, starts with "MIT License", and contains "Copyright (c) 2026 Abdul Sameer".
2. Root package.json and frontend/package.json declare "license": "MIT".
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

EXPECTED_HOLDER = "Copyright (c) 2026 Abdul Sameer"
EXPECTED_LICENSE = "MIT"


def check_repo_license(repo_root: Path | None = None) -> list[str]:
    """Return a list of error strings (empty list means PASS)."""
    root = repo_root or Path(__file__).resolve().parent.parent
    errors: list[str] = []

    license_path = root / "LICENSE"
    if not license_path.is_file():
        errors.append("Missing root LICENSE file.")
    else:
        text = license_path.read_text(encoding="utf-8")
        if not text.startswith("MIT License"):
            errors.append("LICENSE must start with 'MIT License'.")
        if EXPECTED_HOLDER not in text:
            errors.append(f"LICENSE must contain '{EXPECTED_HOLDER}'.")

    for rel in ("package.json", "frontend/package.json"):
        pkg_path = root / rel
        if not pkg_path.is_file():
            errors.append(f"Missing {rel}.")
            continue
        try:
            data = json.loads(pkg_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            errors.append(f"Invalid JSON in {rel}: {exc}")
            continue
        actual = data.get("license")
        if actual != EXPECTED_LICENSE:
            errors.append(f"{rel} must set '\"license\": \"{EXPECTED_LICENSE}\"' (found {actual!r}).")

    return errors


def main() -> int:
    errors = check_repo_license()
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print(f"OK: MIT LICENSE ({EXPECTED_HOLDER}) and package.json license fields verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
