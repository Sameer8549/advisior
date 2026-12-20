"""Tests for stdlib ASGI bootstrap launcher: fast listen, single lifespan, SSE, middleware & failure."""

from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from app.bootstrap import create_bootstrap_app
from app.middleware import SecurityAndLoggingMiddleware, SlidingWindowRateLimiter


def test_bootstrap_slow_import_lifespan_once_sse_and_middleware() -> None:
    events: list[str] = []

    def slow_loader():
        time.sleep(0.25)

        @asynccontextmanager
        async def lifespan(_app: FastAPI):
            events.append("startup")
            try:
                yield
            finally:
                events.append("shutdown")

        real = FastAPI(lifespan=lifespan)
        real.add_middleware(
            SecurityAndLoggingMiddleware,
            max_body_bytes=128,
            trusted_proxy_count=1,
            limiter=SlidingWindowRateLimiter(max_requests=50, window_seconds=60.0),
        )

        @real.get("/ready")
        async def ready():
            return {"status": "ready", "delegated": True}

        @real.get("/v1/stream")
        async def stream():
            async def _gen():
                yield b"data: chunk1\n\n"
                await asyncio.sleep(0.01)
                yield b"data: chunk2\n\n"

            return StreamingResponse(_gen(), media_type="text/event-stream")

        @real.post("/v1/echo")
        async def echo(req: Request):
            body = await req.body()
            return {"len": len(body)}

        return real

    boot = create_bootstrap_app(app_loader=slow_loader)
    with TestClient(boot) as client:
        # Immediately answers /health (200), /ready (503 warming_up), and other paths (503 + Retry-After)
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        r_warm = client.get("/ready")
        assert r_warm.status_code == 503
        assert r_warm.json()["checks"]["bootstrap"]["status"] == "warming_up"

        early = client.get("/v1/stream")
        assert early.status_code == 503
        assert early.headers.get("retry-after") == "3"

        # Wait until background loader finishes
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            rr = client.get("/ready")
            if rr.status_code == 200:
                break
            time.sleep(0.05)
        assert rr.status_code == 200
        assert rr.json()["delegated"] is True
        assert rr.headers.get("x-request-id") is not None

        # SSE streaming passes through untouched
        with client.stream("GET", "/v1/stream") as sr:
            assert sr.status_code == 200
            chunks = b"".join(sr.iter_bytes()).decode("utf-8")
            assert "data: chunk1" in chunks and "data: chunk2" in chunks

        # Request-size middleware still applies through delegation
        big = client.post(
            "/v1/echo",
            content=b"x" * 2048,
            headers={"content-type": "application/octet-stream"},
        )
        assert big.status_code == 413

    assert events == ["startup", "shutdown"]


def test_bootstrap_import_failure_reported_honestly_without_crash() -> None:
    def broken_loader():
        raise ImportError("simulated broken module")

    boot = create_bootstrap_app(app_loader=broken_loader)
    with TestClient(boot) as client:
        deadline = time.monotonic() + 2.0
        r = client.get("/ready")
        while time.monotonic() < deadline:
            r = client.get("/ready")
            if r.json().get("checks", {}).get("bootstrap", {}).get("status") == "error":
                break
            time.sleep(0.05)
        assert client.get("/health").status_code == 200
        assert r.status_code == 503
        assert r.json()["checks"]["bootstrap"]["status"] == "error"
        assert "simulated broken module" in r.json()["checks"]["bootstrap"]["detail"]

        other = client.get("/v1/crops")
        assert other.status_code == 503
        assert other.headers.get("retry-after") == "10"
