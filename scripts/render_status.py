"""Render docs/STATUS.md from a live /ready endpoint (or a saved /ready JSON file).

Usage:
    backend/.venv/Scripts/python.exe scripts/render_status.py --url http://127.0.0.1:8000/ready
    backend/.venv/Scripts/python.exe scripts/render_status.py --input path/to/ready.json
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
STATUS_DOC = REPO_ROOT / "docs" / "STATUS.md"


def render_status_markdown(ready_payload: dict, *, source_label: str) -> str:
    checks = ready_payload.get("checks") or {}
    overall = str(ready_payload.get("status") or "unknown").upper()
    rules = checks.get("rules") or {}
    model = checks.get("model") or {}
    db = checks.get("db") or {}
    configured = checks.get("providers") or {}
    probes = checks.get("provider_probes") or {}
    groq_models = checks.get("groq_models") or {}
    warnings = checks.get("startup_warnings") or []

    lines = [
        "# Service & Provider Status",
        "",
        (
            f"> Generated automatically by `scripts/render_status.py` at `{datetime.now(UTC).isoformat()}` "
            f"from `{source_label}` (zero secrets included)."
        ),
        "",
        f"**Overall readiness:** `{overall}`",
        "",
        "## Core Components",
        "",
        "| Component | Status | Detail |",
        "| --- | --- | --- |",
        (
            f"| Rules Engine | `{rules.get('status', 'unknown')}` | "
            f"version=`{rules.get('version', 'n/a')}`, crops=`{rules.get('crop_count', 0)}` |"
        ),
        f"| Database | `{db.get('status', 'unknown')}` | {db.get('detail', '')} |",
        (
            f"| Crop ML Model | `{model.get('status', 'unknown')}` | "
            f"loaded=`{model.get('loaded', False)}`, sklearn=`{model.get('installed_sklearn', 'n/a')}` |"
        ),
        (
            f"| Groq Model Check | `{'ok' if not groq_models.get('missing_models') else 'degraded'}` | "
            f"checked=`{groq_models.get('models_checked', False)}`, "
            f"missing=`{len(groq_models.get('missing_models') or [])}` |"
        ),
        "",
        "## External Providers",
        "",
        "| Provider | Configured | Probe Status | Latency (ms) | Checked At |",
        "| --- | --- | --- | --- | --- |",
    ]
    alias_map = {"agmarknet": "data_gov_in"}
    norm_configured = dict(configured)
    if "data_gov_in" in norm_configured:
        norm_configured["agmarknet"] = norm_configured["data_gov_in"]
    all_providers = sorted(
        (set(configured.keys()) - set(alias_map.values())) | set(probes.keys())
    )
    for name in all_providers:
        is_cfg = "yes" if norm_configured.get(name) else "no"
        probe = probes.get(name) or {}
        p_status = str(
            probe.get("status")
            or ("unprobed" if configured.get(name) else "unconfigured")
        )
        lat = probe.get("latency_ms")
        lat_str = f"{lat:.1f}" if isinstance(lat, (int, float)) else "--"
        checked_at = str(probe.get("checked_at") or "--")
        lines.append(
            f"| `{name}` | {is_cfg} | `{p_status}` | {lat_str} | `{checked_at}` |"
        )

    lines.extend(["", "## Startup Warnings", ""])
    if warnings:
        for w in warnings:
            lines.append(f"- {w}")
    else:
        lines.append("- None")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000/ready")
    parser.add_argument("--input", default="")
    parser.add_argument("--output", default=str(STATUS_DOC))
    args = parser.parse_args()

    if args.input:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        label = args.input
    else:
        resp = httpx.get(args.url, timeout=60.0)
        payload = resp.json()
        label = args.url

    md = render_status_markdown(payload, source_label=label)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"Wrote {out} ({len(md)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
