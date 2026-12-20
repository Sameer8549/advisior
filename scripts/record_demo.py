"""Record a real-backend phone-viewport demo video and screenshots into docs/media/.

Refuses to run when E2E_MOCK_PROVIDERS=1 (AGENTS.md §1: zero fake demo mode).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = REPO_ROOT / "frontend"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--locale", choices=["en", "kn", "hi", "te", "ta"], default="kn"
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:4173")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    if os.environ.get("E2E_MOCK_PROVIDERS") == "1":
        print("ERROR: Refusing to record demo video with E2E_MOCK_PROVIDERS=1.")
        return 1

    # Verify real backend & frontend are reachable before recording
    for label, url in [
        ("backend", f"{args.backend_url}/health"),
        ("frontend", args.base_url),
    ]:
        try:
            r = httpx.get(url, timeout=5.0)
            if r.status_code != 200:
                print(f"ERROR: {label} returned HTTP {r.status_code} at {url}")
                return 1
        except (OSError, httpx.RequestError, TimeoutError) as exc:
            print(f"ERROR: {label} unreachable at {url}: {exc}")
            return 1

    npx_bin = shutil.which("npx")
    if not npx_bin:
        print("ERROR: npx not found on PATH.")
        return 1

    env = os.environ.copy()
    env["RECORD_DEMO"] = "1"
    env["DEMO_LOCALE"] = args.locale
    env["E2E_BASE_URL"] = args.base_url

    cmd = [
        npx_bin,
        "playwright",
        "test",
        "e2e/recordDemo.spec.ts",
        "--project=chromium",
        "--timeout=120000",
    ]
    res = subprocess.run(cmd, cwd=str(FRONTEND_DIR), env=env, check=False)
    return int(res.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
