"""API, security, rate-limit, CORS, validation, and structured logging tests."""

from __future__ import annotations

import importlib.util
import json
import logging
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _offline_provider_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "openai/gpt-oss-120b"},
                        {"id": "openai/gpt-oss-20b"},
                        {"id": "whisper-large-v3-turbo"},
                        {"id": "openai/gpt-oss-safeguard-20b"},
                    ]
                },
            )
        if "open-meteo.com" in str(request.url):
            return httpx.Response(
                200, json={"latitude": 12.97, "longitude": 77.59, "current": {"temperature_2m": 25.0}}
            )
        return httpx.Response(200, json={"status": "ok", "records": []})

    return httpx.MockTransport(handler)


def _make_client(tmp_path: Path, **overrides) -> TestClient:
    defaults = {
        "FRONTEND_ORIGIN": "http://localhost:4173",
        "DB_PATH": str(tmp_path / "test.db"),
        "TRUSTED_PROXY_COUNT": 1,
        "RATE_LIMIT_MAX_REQUESTS": 50,
        "RATE_LIMIT_WINDOW_SECONDS": 60,
        "MAX_REQUEST_BODY_BYTES": 65536,
        "SARVAM_API_KEY": "",
        "GNANI_API_KEY": "",
        "GROQ_API_KEY": "",
        "DATA_GOV_IN_API_KEY": "",
    }
    defaults.update(overrides)
    app = create_app(Settings(_env_file=None, **defaults), provider_transport=_offline_provider_transport())
    return TestClient(app)


def test_health_and_ready_endpoints(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json() == {"status": "ok"}

        r = client.get("/ready")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "ready"
        assert data["checks"]["rules"]["status"] == "ok"
        assert data["checks"]["db"]["status"] == "ok"
        assert "installed_sklearn" in data["checks"]["model"]
        assert set(data["checks"]["providers"].keys()) == {
            "sarvam",
            "gnani",
            "groq",
            "data_gov_in",
            "open_meteo",
        }
        # All provider states must be booleans, never key strings
        assert all(isinstance(v, bool) for v in data["checks"]["providers"].values())


def test_ready_reports_sklearn_version_mismatch(tmp_path: Path, monkeypatch) -> None:
    from app.services.ml_model import ModelStatus

    mismatch_status = ModelStatus(
        loaded=False,
        reason="sklearn version mismatch: expected 0.0.0-old, installed 1.9.1",
        installed_sklearn="1.9.1",
        expected_sklearn="0.0.0-old",
    )
    monkeypatch.setattr("app.main.load_ml_model", lambda: mismatch_status)
    monkeypatch.setattr("app.routers.health.load_ml_model", lambda: mismatch_status)

    with _make_client(tmp_path) as client:
        import time

        deadline = time.monotonic() + 3.0
        r = client.get("/ready")
        while time.monotonic() < deadline and r.json()["checks"]["model"]["status"] == "warming_up":
            time.sleep(0.05)
            r = client.get("/ready")
        assert r.status_code == 200
        model_check = r.json()["checks"]["model"]
        assert model_check["loaded"] is False
        assert model_check["status"] == "degraded"
        assert model_check["expected_sklearn"] == "0.0.0-old"
        assert "mismatch" in model_check["reason"]

        rec = client.post(
            "/v1/recommend",
            json={
                "soil": "black",
                "season": "kharif",
                "rain": "medium",
                "water": "rainfed",
                "soil_card": {"n": 40, "p": 40, "k": 40, "ph": 6.8},
            },
        )
        assert rec.status_code == 200
        assert rec.json()["ml_used"] is False
        assert len(rec.json()["recommendations"]) == 3


def test_openapi_and_crops_under_v1(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        paths = openapi.json()["paths"]
        assert "/v1/recommend" in paths
        assert "/v1/crops" in paths

        crops = client.get("/v1/crops")
        assert crops.status_code == 200
        assert crops.json()["count"] == 8


def test_recommend_exact_crop_result_shape(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        resp = client.post(
            "/v1/recommend",
            json={
                "soil": "black",
                "season": "kharif",
                "rain": "medium",
                "water": "rainfed",
                "locale": "en",
                "soil_card": {"n": 40, "p": 60, "k": 25, "ph": 6.8},
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        expected_top = {
            "recommendations",
            "excluded",
            "improve",
            "no_strong_match",
            "ml_used",
            "rules_version",
            "sources",
        }
        assert expected_top.issubset(body.keys())
        assert len(body["recommendations"]) == 3

        expected_crop_keys = {
            "name",
            "local",
            "tone",
            "score",
            "fit",
            "reason",
            "facts",
            "why",
            "warning",
            "sowing",
            "water",
            "duration",
            "risk",
            "breakdown",
        }
        for rec in body["recommendations"]:
            assert set(rec.keys()) == expected_crop_keys
            assert set(rec["local"].keys()) == {"en", "kn", "hi", "te", "ta"}
            assert 1 <= rec["score"] <= 5
            assert len(rec["sowing"]) == 2
            assert sum(f["weight_pct"] for f in rec["breakdown"]["factors"]) == 100


def test_readable_422_on_invalid_input(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        resp = client.post(
            "/v1/recommend",
            json={
                "soil": "volcanic",
                "season": "kharif",
                "rain": "medium",
                "water": "rainfed",
            },
        )
        assert resp.status_code == 422
        body = resp.json()
        assert body["detail"].startswith("Invalid input:")
        assert body["errors"][0]["field"] == "soil"


def test_cors_header_from_frontend_origin(tmp_path: Path) -> None:
    with _make_client(tmp_path, FRONTEND_ORIGIN="https://crop.example.in") as client:
        ok = client.options(
            "/v1/recommend",
            headers={"Origin": "https://crop.example.in", "Access-Control-Request-Method": "POST"},
        )
        assert ok.headers.get("access-control-allow-origin") == "https://crop.example.in"

        bad = client.options(
            "/v1/recommend",
            headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "POST"},
        )
        assert "access-control-allow-origin" not in bad.headers


def test_rate_limit_honors_trusted_proxy_count(tmp_path: Path) -> None:
    with _make_client(tmp_path, TRUSTED_PROXY_COUNT=2, RATE_LIMIT_MAX_REQUESTS=2) as client:
        # With TRUSTED_PROXY_COUNT=2, client IP is second from right ("203.0.113.5")
        headers_a = {"X-Forwarded-For": "198.51.100.1, 203.0.113.5, 10.0.0.1"}
        assert client.get("/health", headers=headers_a).status_code == 200
        assert client.get("/health", headers=headers_a).status_code == 200
        limited = client.get("/health", headers=headers_a)
        assert limited.status_code == 429
        assert "Retry-After" in limited.headers

        # Different client IP in second-from-right slot is unaffected
        headers_b = {"X-Forwarded-For": "198.51.100.1, 203.0.113.99, 10.0.0.1"}
        assert client.get("/health", headers=headers_b).status_code == 200


def test_request_size_limit(tmp_path: Path) -> None:
    with _make_client(tmp_path, MAX_REQUEST_BODY_BYTES=1024) as client:
        oversized = {
            "soil": "black",
            "season": "kharif",
            "rain": "medium",
            "water": "rainfed",
            "pad": "x" * 1500,
        }
        resp = client.post("/v1/recommend", json=oversized)
        assert resp.status_code == 413


def test_structured_json_logs_without_pii(tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.INFO, logger="advisior.access")
    with _make_client(tmp_path) as client:
        resp = client.post(
            "/v1/recommend",
            headers={"X-Request-ID": "req-test-123"},
            json={
                "soil": "black",
                "season": "kharif",
                "rain": "medium",
                "water": "rainfed",
                "soil_card": {"n": 42, "p": 31, "k": 29, "ph": 6.7},
            },
        )
        assert resp.status_code == 200
        assert resp.headers.get("X-Request-ID") == "req-test-123"

    records = [json.loads(rec.message) for rec in caplog.records if rec.name == "advisior.access"]
    assert len(records) >= 1
    entry = records[-1]
    assert entry["request_id"] == "req-test-123"
    assert entry["method"] == "POST"
    assert entry["path"] == "/v1/recommend"
    assert entry["status_code"] == 200
    assert "duration_ms" in entry
    serialized = json.dumps(entry)
    assert "soil_card" not in serialized
    assert "6.7" not in serialized


def test_openapi_types_no_drift() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    script_path = repo_root / "scripts" / "gen_openapi_types.py"
    spec = importlib.util.spec_from_file_location("gen_openapi_types", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main(["--check"]) == 0
