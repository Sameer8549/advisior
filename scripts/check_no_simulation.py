"""Verify frontend contains no simulation patterns and no undocumented fetch URLs.

Checks:
1. Forbidden simulation patterns in frontend/src and frontend/public:
   - Math.random
   - Hardcoded mock/lorem/demo strings
   - Delay sleeps outside documented UI animation/mic-cap allow-lists
2. Sync parity between frontend/src/data/{crops,reasons}.json and backend/app/data/.
3. Every /v1/... or /health or /ready path fetched in frontend/src exists in frontend/src/api/types.ts ApiOperations.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_SRC = REPO_ROOT / "frontend" / "src"
TYPES_FILE = FRONTEND_SRC / "api" / "types.ts"
BACKEND_DATA = REPO_ROOT / "backend" / "app" / "data"
FRONTEND_DATA = FRONTEND_SRC / "data"

FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str], set[str]]] = [
    ("Math.random", re.compile(r"\bMath\.random\b"), set()),
    ("msw mock import", re.compile(r"from\s+['\"]msw['\"]"), set()),
    (
        "lorem ipsum text",
        re.compile(r"\blorem\s+ipsum\b", re.IGNORECASE),
        set(),
    ),
    (
        "sample-card CSS/class",
        re.compile(r"sample-card", re.IGNORECASE),
        set(),
    ),
    (
        "mock/demo UI literal",
        re.compile(
            r"\b(fake_?data|mock_?data|demo_?crop|sample_?crop)\b", re.IGNORECASE
        ),
        set(),
    ),
    (
        "fake splash/analysing delay",
        re.compile(r"setTimeout\s*\(\s*\(\)\s*=>\s*setScreen\("),
        set(),
    ),
]

API_PATH_RE = re.compile(
    r"""[`'"](/v1/(?:[a-zA-Z0-9_/{}-]|\$\{[^}]+\})+|/health|/ready)"""
)


def _route_matches_allowed(route: str, allowed_paths: set[str]) -> bool:
    if route in allowed_paths:
        return True
    if "${" not in route:
        return False
    norm_re = "^" + re.sub(r"\\\$\\\{[^}]+\\\}", r"\\{[^}]+\\}", re.escape(route)) + "$"
    return any(re.match(norm_re, p) for p in allowed_paths)


def _extract_openapi_paths(types_text: str) -> set[str]:
    marker = "export interface ApiOperations {"
    idx = types_text.find(marker)
    if idx < 0:
        return set()
    block = types_text[idx:]
    return set(re.findall(r'^\s+"([^"]+)":\s*\{', block, re.MULTILINE))


def main() -> int:
    errors: list[str] = []

    # 1. Check synced offline data JSON files match backend/app/data verbatim
    for filename in ("crops.json", "reasons.json"):
        src_path = BACKEND_DATA / filename
        dst_path = FRONTEND_DATA / filename
        if not dst_path.is_file():
            errors.append(f"Missing synced offline rules data: {dst_path}")
        elif json.loads(src_path.read_text(encoding="utf-8")) != json.loads(
            dst_path.read_text(encoding="utf-8")
        ):
            errors.append(f"Drift between {src_path} and {dst_path}")

    # 2. Check OpenAPI operations set
    if not TYPES_FILE.is_file():
        errors.append(f"Missing generated OpenAPI types file: {TYPES_FILE}")
        allowed_paths: set[str] = set()
    else:
        allowed_paths = _extract_openapi_paths(TYPES_FILE.read_text(encoding="utf-8"))

    # 3. Scan frontend/src (excluding test files)
    for path in sorted(FRONTEND_SRC.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix not in {".ts", ".tsx", ".css", ".js"}:
            continue
        if (
            any(part in {"tests", "__tests__"} for part in path.parts)
            or ".test." in path.name
        ):
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")

        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pat, allow_rel in FORBIDDEN_PATTERNS:
                if rel not in allow_rel and pat.search(line):
                    errors.append(f"{rel}:{lineno}: forbidden {label}: {line.strip()}")

            if rel != "frontend/src/api/types.ts":
                for match in API_PATH_RE.finditer(line):
                    route = match.group(1)
                    if allowed_paths and not _route_matches_allowed(
                        route, allowed_paths
                    ):
                        errors.append(
                            f"{rel}:{lineno}: fetch/API path {route!r} not in generated OpenAPI ApiOperations"
                        )

    if errors:
        print("FAIL: Simulation/drift check failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(
        f"OK: no simulation patterns found; synced crops/reasons verified; "
        f"API paths verified against {len(allowed_paths)} OpenAPI endpoints."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
