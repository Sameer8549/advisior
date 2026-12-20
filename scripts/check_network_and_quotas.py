"""Check network reachability (npm, PyPI, Open-Meteo) and external provider readiness/quotas.

Never prints or logs API keys or secrets.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings


async def check_all() -> dict[str, object]:
    settings = get_settings()
    report: dict[str, object] = {}

    async with httpx.AsyncClient(timeout=20.0) as client:
        for name, url in [
            ("npm_registry", "https://registry.npmjs.org/-/ping"),
            ("pypi", "https://pypi.org/simple/fastapi/"),
            (
                "open_meteo",
                f"{settings.OPENMETEO_BASE_URL.rstrip('/')}/forecast?latitude=12.97&longitude=77.59&current=temperature_2m&forecast_days=1",
            ),
        ]:
            try:
                r = await client.get(url)
                report[name] = {"ok": r.status_code < 400, "status": r.status_code}
            except httpx.RequestError as exc:
                report[name] = {"ok": False, "error": type(exc).__name__}

        # Groq quota check (1 minimal token call)
        if settings.GROQ_API_KEY.strip():
            try:
                r = await client.post(
                    f"{settings.GROQ_BASE_URL.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
                    json={
                        "model": settings.GROQ_MODEL_FAST,
                        "messages": [{"role": "user", "content": "hi"}],
                        "max_tokens": 3,
                    },
                )
                report["groq"] = {
                    "ok": r.status_code == 200,
                    "status": r.status_code,
                    "remaining_requests": r.headers.get(
                        "x-ratelimit-remaining-requests"
                    ),
                    "remaining_tokens": r.headers.get("x-ratelimit-remaining-tokens"),
                    "reset_requests": r.headers.get("x-ratelimit-reset-requests"),
                }
            except httpx.RequestError as exc:
                report["groq"] = {"ok": False, "error": type(exc).__name__}
        else:
            report["groq"] = {"ok": False, "error": "missing_key"}

        # Sarvam reachability (key presence + minimal GET)
        if settings.SARVAM_API_KEY.strip():
            try:
                r = await client.post(
                    f"{settings.SARVAM_BASE_URL.rstrip('/')}/translate",
                    headers={"api-subscription-key": settings.SARVAM_API_KEY},
                    json={
                        "input": "hello",
                        "source_language_code": "en-IN",
                        "target_language_code": "hi-IN",
                        "model": settings.SARVAM_TRANSLATE_MODEL,
                    },
                )
                report["sarvam"] = {"ok": r.status_code == 200, "status": r.status_code}
            except httpx.RequestError as exc:
                report["sarvam"] = {"ok": False, "error": type(exc).__name__}
        else:
            report["sarvam"] = {"ok": False, "error": "missing_key"}

        # Gnani reachability (configured flag; avoids consuming TTS quota unnecessarily)
        report["gnani"] = {
            "ok": bool(settings.GNANI_API_KEY.strip()),
            "configured": bool(settings.GNANI_API_KEY.strip()),
        }

        # data.gov.in Agmarknet minimal 1-record ping
        if settings.DATA_GOV_IN_API_KEY.strip():
            try:
                r = await client.get(
                    settings.AGMARKNET_BASE_URL,
                    params={
                        "api-key": settings.DATA_GOV_IN_API_KEY,
                        "format": "json",
                        "limit": 1,
                    },
                )
                report["data_gov_in"] = {
                    "ok": r.status_code == 200,
                    "status": r.status_code,
                }
            except httpx.RequestError as exc:
                report["data_gov_in"] = {"ok": False, "error": type(exc).__name__}
        else:
            report["data_gov_in"] = {"ok": False, "error": "missing_key"}

    return report


def main() -> int:
    report = asyncio.run(check_all())
    print(json.dumps(report, indent=2))
    all_ok = all(bool(v.get("ok")) for v in report.values() if isinstance(v, dict))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
