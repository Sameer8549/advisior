"""Pure-ASGI security, rate-limiting, size-limit, streaming, and structured JSON logging middleware."""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from collections import defaultdict, deque
from datetime import UTC, datetime
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("advisior.access")

_SIGNED_CARD_PATH_RE = re.compile(r"^/v1/whatsapp/card/[A-Za-z0-9_-]{8,1024}\.[A-Za-z0-9_-]{20,80}\.png$")

_RATE_LIMIT_MESSAGES: dict[str, str] = {
    "en": "Too many requests right now. Please try again later.",
    "kn": "ಈಗ ತುಂಬಾ ವಿನಂತಿಗಳಾಗಿವೆ. ದಯವಿಟ್ಟು ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    "hi": "अभी बहुत अधिक अनुरोध आए हैं। कृपया थोड़ी देर बाद फिर प्रयास करें।",
    "te": "ప్రస్తుతం చాలా అభ్యర్థనలు వచ్చాయి. దయచేసి కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి.",
    "ta": "இப்போது அதிக கோரிக்கைகள் வந்துள்ளன. தயவுசெய்து சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.",
}


def _is_expensive_path(path: str) -> bool:
    return path.startswith("/v1/voice/") or path == "/v1/ask" or path.startswith("/v1/soil-card/")


def _detect_reply_lang(query_bytes: bytes, raw_headers: list[tuple[bytes, bytes]]) -> str:
    q = query_bytes.decode("latin-1") if query_bytes else ""
    m = re.search(r"(?:^|&)lang=(en|kn|hi|te|ta)(?:&|$)", q)
    if m:
        return m.group(1)
    al = (_header_value(raw_headers, b"accept-language") or "").lower()
    for code in ("kn", "hi", "te", "ta", "en"):
        if al.startswith(code) or f",{code}" in al or f" {code}" in al:
            return code
    return "en"


def is_signed_card_route(method: str, path: str, raw_path: str = "") -> bool:
    """Return True strictly for a single-segment GET /v1/whatsapp/card/<payload>.<sig>.png path."""
    if method != "GET":
        return False
    if raw_path and ("%" in raw_path or ".." in raw_path or not _SIGNED_CARD_PATH_RE.fullmatch(raw_path)):
        return False
    return bool(_SIGNED_CARD_PATH_RE.fullmatch(path))


def extract_client_ip(request: Request, trusted_proxy_count: int) -> str:
    """Resolve client IP from X-Forwarded-For honoring TRUSTED_PROXY_COUNT."""
    direct_host = request.client.host if request.client else "unknown"
    return extract_client_ip_from_headers(request.headers.items(), direct_host, trusted_proxy_count)


def extract_client_ip_from_headers(
    headers: Any,
    direct_host: str,
    trusted_proxy_count: int,
) -> str:
    """Resolve client IP from raw ASGI or Starlette headers honoring TRUSTED_PROXY_COUNT."""
    if trusted_proxy_count <= 0:
        return direct_host

    xff = ""
    for k, v in headers:
        key = k.decode("latin-1").lower() if isinstance(k, bytes) else str(k).lower()
        if key == "x-forwarded-for":
            xff = v.decode("latin-1").strip() if isinstance(v, bytes) else str(v).strip()
            break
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


def _header_value(raw_headers: list[tuple[bytes, bytes]], name: bytes) -> str | None:
    target = name.lower()
    for k, v in raw_headers:
        if k.lower() == target:
            return v.decode("latin-1")
    return None


def _set_header(
    raw_headers: list[tuple[bytes, bytes]], name: bytes, value: bytes, *, replace: bool = True
) -> None:
    target = name.lower()
    if replace:
        raw_headers[:] = [(k, v) for k, v in raw_headers if k.lower() != target]
        raw_headers.append((name, value))
    elif not any(k.lower() == target for k, _ in raw_headers):
        raw_headers.append((name, value))


class SecurityAndLoggingMiddleware:
    """Pure ASGI middleware enforcing body caps, rate limits, streaming headers, and PII-free logs.

    Avoids Starlette BaseHTTPMiddleware so SSE StreamingResponse frames flush immediately
    with zero memory-channel buffering.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        max_body_bytes: int,
        trusted_proxy_count: int,
        limiter: SlidingWindowRateLimiter,
        expensive_limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.trusted_proxy_count = trusted_proxy_count
        self.limiter = limiter
        self.expensive_limiter = expensive_limiter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        raw_headers = list(scope.get("headers") or [])
        request_id = (_header_value(raw_headers, b"x-request-id") or "").strip() or uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        start = time.monotonic()
        path = str(scope.get("path") or "/")
        method = str(scope.get("method") or "GET")

        if path == "/v1/voice/transcribe":
            max_allowed = 2_200_000
        elif path == "/v1/soil-card/parse":
            max_allowed = 11_000_000
        else:
            max_allowed = self.max_body_bytes

        status_code = 500
        logged = False

        def _log_once(code: int) -> None:
            nonlocal logged
            if logged:
                return
            logged = True
            duration_ms = round((time.monotonic() - start) * 1000.0, 2)
            logger.info(
                json.dumps(
                    {
                        "ts": datetime.now(UTC).isoformat(),
                        "level": "ERROR" if code >= 500 else "WARNING" if code >= 400 else "INFO",
                        "event": "http_request",
                        "request_id": request_id,
                        "method": method,
                        "path": path,
                        "status_code": code,
                        "duration_ms": duration_ms,
                    }
                )
            )

        async def wrapped_send(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                headers = list(message.get("headers") or [])
                _set_header(headers, b"x-request-id", request_id.encode("latin-1"), replace=True)
                _set_header(headers, b"x-content-type-options", b"nosniff", replace=False)
                _set_header(headers, b"x-frame-options", b"DENY", replace=False)
                _set_header(headers, b"referrer-policy", b"strict-origin-when-cross-origin", replace=False)
                _set_header(headers, b"cross-origin-resource-policy", b"cross-origin", replace=False)
                _set_header(
                    headers,
                    b"permissions-policy",
                    b"geolocation=(self), microphone=(self), camera=(self), interest-cohort=()",
                    replace=False,
                )
                if (
                    path.startswith("/v1/soil-card")
                    or path.startswith("/v1/voice")
                    or path.startswith("/v1/ask")
                ):
                    _set_header(headers, b"cache-control", b"no-store", replace=False)
                if path == "/v1/ask":
                    _set_header(headers, b"x-accel-buffering", b"no", replace=False)
                message = {**message, "headers": headers}
            elif message["type"] == "http.response.body" and not message.get("more_body", False):
                _log_once(status_code)
            await send(message)

        async def _send_json_error(resp: JSONResponse) -> None:
            await resp(scope, receive, wrapped_send)
            _log_once(resp.status_code)

        content_length = _header_value(raw_headers, b"content-length")
        if content_length is not None:
            try:
                if int(content_length) > max_allowed:
                    await _send_json_error(
                        JSONResponse(
                            status_code=413,
                            content={
                                "detail": f"Request body exceeds limit of {max_allowed} bytes.",
                                "request_id": request_id,
                            },
                        )
                    )
                    return
            except ValueError:
                await _send_json_error(
                    JSONResponse(
                        status_code=400,
                        content={"detail": "Invalid Content-Length header.", "request_id": request_id},
                    )
                )
                return

        # Read and bound request body before downstream call so oversized chunked bodies get 413
        buffered_messages: list[Message] = []
        total_bytes = 0
        if method in {"POST", "PUT", "PATCH"}:
            while True:
                msg = await receive()
                if msg["type"] != "http.request":
                    buffered_messages.append(msg)
                    if msg["type"] == "http.disconnect":
                        break
                    continue
                body_part = msg.get("body", b"")
                total_bytes += len(body_part)
                if total_bytes > max_allowed:
                    await _send_json_error(
                        JSONResponse(
                            status_code=413,
                            content={
                                "detail": f"Request body exceeds limit of {max_allowed} bytes.",
                                "request_id": request_id,
                            },
                        )
                    )
                    return
                buffered_messages.append(msg)
                if not msg.get("more_body", False):
                    break

        msg_idx = 0

        async def replaying_receive() -> Message:
            nonlocal msg_idx
            if msg_idx < len(buffered_messages):
                m = buffered_messages[msg_idx]
                msg_idx += 1
                return m
            return await receive()

        client_info = scope.get("client")
        direct_host = str(client_info[0]) if client_info else "unknown"
        client_ip = extract_client_ip_from_headers(raw_headers, direct_host, self.trusted_proxy_count)
        # Signed card GETs verify HMAC first and apply their own strict invalid-token limiter
        # in the router so Twilio's shared egress IPs are never throttled on valid card fetches.
        # Match the exact full-path regex (rejecting extra segments, encoded slashes, traversal,
        # and trailing paths after .png).
        raw_path_bytes = scope.get("raw_path")
        raw_path = raw_path_bytes.decode("latin-1") if isinstance(raw_path_bytes, (bytes, bytearray)) else ""
        if not is_signed_card_route(method, path, raw_path):
            active_limiter = (
                self.expensive_limiter
                if (self.expensive_limiter is not None and _is_expensive_path(path))
                else self.limiter
            )
            allowed, retry_after = active_limiter.allow(client_ip)
            if not allowed:
                lang = _detect_reply_lang(scope.get("query_string") or b"", raw_headers)
                await _send_json_error(
                    JSONResponse(
                        status_code=429,
                        content={
                            "detail": _RATE_LIMIT_MESSAGES[lang],
                            "retry_after_seconds": retry_after,
                            "request_id": request_id,
                        },
                        headers={"Retry-After": str(retry_after)},
                    )
                )
                return

        try:
            await self.app(scope, replaying_receive if buffered_messages else receive, wrapped_send)
        finally:
            _log_once(status_code)
