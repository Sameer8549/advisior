"""Zero-dependency async load test runner (50 concurrent users, realistic mixed traffic).

Uses FastAPI in-process ASGI with mocked external providers by default so CI and local
runs never burn live API quotas while still measuring real FastAPI, Pydantic, rules,
SQLite, middleware, and SSE overhead against docs/SLO.md budgets.

Usage:
    backend/.venv/Scripts/python.exe scripts/run_load_test.py --users 50 --duration 12
"""

from __future__ import annotations

import argparse
import asyncio
import gc
import io
import json
import logging
import math
import random
import statistics
import sys
import tempfile
import time
import wave
from collections import defaultdict
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config import Settings
from app.main import create_app


def _tiny_wav() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)
    return buf.getvalue()


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((p / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 2)


def _mock_provider_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "open-meteo" in url:
            return httpx.Response(503, json={"error": "simulated-offline-loadtest"})
        if "api.data.gov.in" in url:
            return httpx.Response(503, json={"error": "simulated-offline-loadtest"})
        if "api.groq.com" in url:
            return httpx.Response(429, json={"error": {"message": "load-test-cap"}})
        if "api.sarvam.ai" in url:
            return httpx.Response(503, json={"error": "simulated-offline-loadtest"})
        if "api.vachana.ai" in url:
            return httpx.Response(503, json={"error": "simulated-offline-loadtest"})
        return httpx.Response(503, json={"error": "blocked-external"})

    return httpx.MockTransport(handler)


async def _run_benchmark(users: int, duration_s: float) -> dict:
    wav = _tiny_wav()
    latencies: dict[str, list[float]] = defaultdict(list)
    errors: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)

    logging.getLogger("advisior").setLevel(logging.CRITICAL)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        cfg = Settings(
            DB_PATH=str(Path(tmp) / "load.db"),
            RATE_LIMIT_MAX_REQUESTS=100_000,
            RATE_LIMIT_WINDOW_SECONDS=60,
            SARVAM_API_KEY="",
            GNANI_API_KEY="",
            GROQ_API_KEY="",
            DATA_GOV_IN_API_KEY="",
        )
        app = create_app(cfg, provider_transport=_mock_provider_transport())
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://loadtest"
        ) as client:
            deadline = time.monotonic() + duration_s

            async def worker(uid: int) -> None:
                rng = random.Random(1000 + uid)
                while time.monotonic() < deadline:
                    roll = rng.random()
                    if roll < 0.40:
                        name = "POST /v1/recommend"
                        t0 = time.perf_counter()
                        r = await client.post(
                            "/v1/recommend",
                            json={
                                "soil": "black",
                                "season": "kharif",
                                "rain": "medium",
                                "water": "rainfed",
                                "locale": "en",
                            },
                        )
                    elif roll < 0.65:
                        name = "GET /v1/insights"
                        t0 = time.perf_counter()
                        r = await client.get(
                            "/v1/insights",
                            params={
                                "crop_id": "jowar",
                                "lat": 12.97,
                                "lon": 77.59,
                                "state": "Karnataka",
                                "district": "Bengaluru",
                                "season": "kharif",
                                "soil": "black",
                            },
                        )
                    elif roll < 0.85:
                        name = "POST /v1/ask"
                        t0 = time.perf_counter()
                        r = await client.post(
                            "/v1/ask",
                            json={
                                "question": "What is PM-KISAN?",
                                "lang": "en",
                                "ui_lang": "en",
                            },
                        )
                    else:
                        name = "POST /v1/voice/transcribe"
                        t0 = time.perf_counter()
                        r = await client.post(
                            "/v1/voice/transcribe",
                            files={"audio": ("clip.wav", wav, "audio/wav")},
                            data={"lang": "en"},
                        )
                    ms = (time.perf_counter() - t0) * 1000.0
                    counts[name] += 1
                    latencies[name].append(ms)
                    if r.status_code >= 500:
                        errors[name] += 1
                    await asyncio.sleep(rng.uniform(0.02, 0.08))

            await asyncio.gather(*(worker(i) for i in range(users)))
        gc.collect()

    summary: dict[str, dict] = {}
    total_req = sum(counts.values())
    total_err = sum(errors.values())
    for name in sorted(counts.keys()):
        vals = latencies[name]
        summary[name] = {
            "requests": counts[name],
            "errors_5xx": errors[name],
            "error_rate_pct": round((errors[name] / max(1, counts[name])) * 100.0, 2),
            "p50_ms": round(statistics.median(vals), 2) if vals else 0.0,
            "p95_ms": _percentile(vals, 95),
            "p99_ms": _percentile(vals, 99),
        }
    return {
        "users": users,
        "duration_s": duration_s,
        "total_requests": total_req,
        "total_5xx": total_err,
        "rps": round(total_req / max(0.1, duration_s), 2),
        "endpoints": summary,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--duration", type=float, default=10.0)
    args = parser.parse_args()
    report = asyncio.run(_run_benchmark(args.users, args.duration))
    print(json.dumps(report, indent=2))
    return 0 if report["total_5xx"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
