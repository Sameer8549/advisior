"""Security, rate-limiting, size-limit, and structured JSON logging middleware."""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections import defaultdict, deque

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

logger = logging.getLogger("advisior.access")


def extract_client_ip(request: Request, trusted_proxy_count: int) -> str:
    """Resolve client IP from X-Forwarded-For honoring TRUSTED_PROXY_COUNT."""
    direct_host = request.client.host if request.client else "unknown"
    if trusted_proxy_count <= 0:
        return direct_host

    xff = request.headers.get("x-forwarded-for", "").strip()
    if not xff:
        return direct_host

    hops = [part.strip() for part in xff.split(",") if part.strip()]
    if not hops:
        return direct_host

    idx = max(0, len(hops) - trusted_proxy_count)
    return hops[idx]


class SlidingWindowRateLimiter:
    """Thread-safe/async-friendly in-memory per-IP rate limiter."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, now: float | None = None) -> tuple[bool, int]:
        ts = time.monotonic() if now is None else now
        bucket = self._hits[key]
        cutoff = ts - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (ts - bucket[0])) + 1)
            return False, retry_after
        bucket.append(ts)
        return True, 0


class SecurityAndLoggingMiddleware(BaseHTTPMiddleware):
    """Enforces body size cap, per-IP rate limit, and structured JSON logs without PII."""

    def __init__(
        self,
        app,
        *,
        max_body_bytes: int,
        trusted_proxy_count: int,
        limiter: SlidingWindowRateLimiter,
    ) -> None:
        super().__init__(app)
        self.max_body_bytes = max_body_bytes
        self.trusted_proxy_count = trusted_proxy_count
        self.limiter = limiter

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        start = time.monotonic()

        if request.url.path == "/v1/voice/transcribe":
            max_allowed = 2_200_000
        elif request.url.path == "/v1/soil-card/parse":
            max_allowed = 11_000_000
        else:
            max_allowed = self.max_body_bytes
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > max_allowed:
                    return self._finish(
                        JSONResponse(
                            status_code=413,
                            content={
                                "detail": f"Request body exceeds limit of {max_allowed} bytes.",
                                "request_id": request_id,
                            },
                        ),
                        request,
                        request_id,
                        start,
                    )
            except ValueError:
                return self._finish(
                    JSONResponse(
                        status_code=400,
                        content={"detail": "Invalid Content-Length header.", "request_id": request_id},
                    ),
                    request,
                    request_id,
                    start,
                )

        body = await request.body()
        if len(body) > max_allowed:
            return self._finish(
                JSONResponse(
                    status_code=413,
                    content={
                        "detail": f"Request body exceeds limit of {max_allowed} bytes.",
                        "request_id": request_id,
                    },
                ),
                request,
                request_id,
                start,
            )

        client_ip = extract_client_ip(request, self.trusted_proxy_count)
        allowed, retry_after = self.limiter.allow(client_ip)
        if not allowed:
            resp = JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Please wait before retrying.",
                    "request_id": request_id,
                },
                headers={"Retry-After": str(retry_after)},
            )
            return self._finish(resp, request, request_id, start)

        response = await call_next(request)
        return self._finish(response, request, request_id, start)

    def _finish(self, response: Response, request: Request, request_id: str, start: float) -> Response:
        duration_ms = round((time.monotonic() - start) * 1000.0, 2)
        response.headers["X-Request-ID"] = request_id
        # Privacy: log structured request metadata only (never IP, body, audio, images, or PII)
        logger.info(
            json.dumps(
                {
                    "event": "http_request",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                }
            )
        )
        return response
