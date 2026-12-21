"""Shared async HTTP base: timeouts, jittered retries, circuit breaker, budgets, and key redaction."""

from __future__ import annotations

import asyncio
import logging
import random
import re
import ssl
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Generic, Literal, TypeVar

import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger("advisior.providers")

T = TypeVar("T")

_QUERY_KEY_RE = re.compile(r"([?&](?:api[-_]?key|key|token|secret)=)[^&\s]+", re.IGNORECASE)
_TRY_AGAIN_MS_RE = re.compile(r"try\s+again\s+in\s+(\d+(?:\.\d+)?)\s*(ms|s)\b", re.IGNORECASE)


def parse_body_retry_after(body_text: str, max_seconds: float = 5.0) -> float | None:
    """Extract sub-second or short retry hint from provider 429 error payloads."""
    m = _TRY_AGAIN_MS_RE.search(body_text)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2).lower()
    secs = val / 1000.0 if unit == "ms" else val
    return max(0.0, min(max_seconds, secs))


def redact_secrets(text: str, secrets: list[str] | None = None) -> str:
    """Strip API keys and key query parameters from strings before logging or raising."""
    cleaned = _QUERY_KEY_RE.sub(r"\1[REDACTED]", text)
    if secrets:
        for secret in secrets:
            s = secret.strip()
            if s:
                cleaned = cleaned.replace(s, "[REDACTED]")
    return cleaned


def parse_retry_after(header_value: str | None, max_seconds: float = 30.0) -> float | None:
    """Parse HTTP Retry-After header (seconds or HTTP-date) safely capped."""
    if not header_value:
        return None
    raw = header_value.strip()
    if not raw:
        return None
    try:
        secs = float(raw)
        return max(0.0, min(max_seconds, secs))
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        delta = (dt - datetime.now(UTC)).total_seconds()
        return max(0.0, min(max_seconds, delta))
    except (TypeError, ValueError):
        return None


class ProviderError(Exception):
    """Structured error raised by provider clients with automatic secret redaction."""

    def __init__(
        self,
        *,
        provider: str,
        code: Literal[
            "timeout",
            "rate_limited",
            "http_error",
            "invalid_response",
            "circuit_open",
            "unconfigured",
            "budget_exceeded",
            "validation_error",
        ],
        message: str,
        status_code: int | None = None,
        retry_after_s: float | None = None,
        retryable: bool = False,
        secrets: list[str] | None = None,
    ) -> None:
        self.provider = provider
        self.code = code
        self.status_code = status_code
        self.retry_after_s = retry_after_s
        self.retryable = retryable
        self.message = redact_secrets(message, secrets)
        super().__init__(f"[{provider}:{code}] {self.message}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "code": self.code,
            "status_code": self.status_code,
            "retry_after_s": self.retry_after_s,
            "retryable": self.retryable,
            "message": self.message,
        }


class ProviderResult(BaseModel, Generic[T]):
    """Standard typed return envelope for all external provider operations."""

    provider: str
    data: T
    latency_ms: float
    fallback_used: bool = False
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    cached: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProbeResult(BaseModel):
    """Cached health probe status used by /ready."""

    provider: str
    configured: bool
    ok: bool
    status: Literal["ok", "unconfigured", "degraded", "unavailable"]
    latency_ms: float = 0.0
    checked_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    detail: str = ""
    warnings: list[str] = Field(default_factory=list)


class CircuitBreaker:
    """Simple async-safe circuit breaker per provider."""

    def __init__(self, failure_threshold: int = 5, recovery_timeout_s: float = 30.0) -> None:
        self.failure_threshold = max(1, failure_threshold)
        self.recovery_timeout_s = max(0.1, recovery_timeout_s)
        self.failures = 0
        self.opened_at: float | None = None
        self.state: Literal["closed", "open", "half_open"] = "closed"

    def allow_request(self) -> bool:
        if self.state == "closed":
            return True
        if self.state == "open":
            if self.opened_at is not None and (time.monotonic() - self.opened_at) >= self.recovery_timeout_s:
                self.state = "half_open"
                return True
            return False
        # half_open allows single probe
        return True

    def record_success(self) -> None:
        self.failures = 0
        self.opened_at = None
        self.state = "closed"

    def record_failure(self) -> None:
        self.failures += 1
        if self.state == "half_open" or self.failures >= self.failure_threshold:
            self.state = "open"
            self.opened_at = time.monotonic()


class TokenBucket:
    """Weighted token bucket enforcing free-tier rate limits without blocking the event loop."""

    def __init__(self, *, capacity: float, refill_per_second: float) -> None:
        self.capacity = max(1.0, float(capacity))
        self.refill_per_second = max(0.01, float(refill_per_second))
        self._tokens = self.capacity
        self._updated_at = time.monotonic()

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = max(0.0, now - self._updated_at)
        self._tokens = min(self.capacity, self._tokens + elapsed * self.refill_per_second)
        self._updated_at = now

    def try_consume(self, weight: float = 1.0) -> tuple[bool, float]:
        """Consume `weight` tokens or return (False, retry_after_seconds)."""
        self._refill()
        needed = max(0.1, float(weight))
        if self._tokens >= needed:
            self._tokens -= needed
            return True, 0.0
        deficit = needed - self._tokens
        wait_s = deficit / self.refill_per_second
        return False, max(1.0, wait_s)


class ProviderBudget:
    """Tracks call counts against a configured per-provider request budget.

    When daily_reset=True, counters reset at UTC midnight (in-memory only until persistent
    storage is verified, so counts reset on container cold start).
    """

    def __init__(
        self,
        max_calls: int | None = None,
        *,
        daily_reset: bool = False,
        provider_name: str = "provider",
    ) -> None:
        self.max_calls = max_calls
        self.daily_reset = daily_reset
        self.provider_name = provider_name
        self.used_calls = 0
        self._day = datetime.now(UTC).strftime("%Y-%m-%d")

    def _roll_day_if_needed(self) -> None:
        if not self.daily_reset:
            return
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        if today != self._day:
            self._day = today
            self.used_calls = 0

    def consume(self) -> bool:
        self._roll_day_if_needed()
        if self.max_calls is not None and self.used_calls >= self.max_calls:
            logger.warning(
                "Provider daily budget reached provider=%s day=%s used=%d cap=%d",
                self.provider_name,
                self._day,
                self.used_calls,
                self.max_calls,
            )
            return False
        self.used_calls += 1
        return True


class BaseProviderClient:
    """Base async httpx client shared across all external providers."""

    provider_name: str = "base"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str = "",
        secrets: list[str] | None = None,
        timeout_s: float = 15.0,
        max_concurrency: int = 5,
        max_retries: int = 2,
        base_backoff_s: float = 0.25,
        max_retry_after_s: float = 5.0,
        failure_threshold: int = 5,
        recovery_timeout_s: float = 30.0,
        probe_ttl_s: float = 60.0,
        budget_limit: int | None = None,
        count_429_as_failure: bool = True,
        token_bucket: TokenBucket | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        verify: bool | ssl.SSLContext = True,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self._secrets = list(secrets or [])
        if self.api_key and self.api_key not in self._secrets:
            self._secrets.append(self.api_key)

        self._timeout = httpx.Timeout(
            timeout=timeout_s,
            connect=min(10.0, timeout_s),
            read=timeout_s,
            write=min(10.0, timeout_s),
            pool=10.0,
        )
        self._transport = transport
        self._verify = verify
        self._default_headers = dict(default_headers or {})
        self._client: httpx.AsyncClient | None = None
        self._semaphore = asyncio.Semaphore(max(1, max_concurrency))
        self.max_retries = max(0, max_retries)
        self.base_backoff_s = max(0.01, base_backoff_s)
        self.max_retry_after_s = max(0.0, max_retry_after_s)
        self.breaker = CircuitBreaker(
            failure_threshold=failure_threshold,
            recovery_timeout_s=recovery_timeout_s,
        )
        self.budget = ProviderBudget(max_calls=budget_limit)
        self.count_429_as_failure = count_429_as_failure
        self.token_bucket = token_bucket
        self.probe_ttl_s = probe_ttl_s
        self._cached_probe: tuple[float, ProbeResult] | None = None

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            kwargs: dict[str, Any] = {
                "base_url": self.base_url,
                "timeout": self._timeout,
                "transport": self._transport,
                "headers": self._default_headers,
                "follow_redirects": True,
            }
            if self._transport is None:
                kwargs["verify"] = self._verify
            self._client = httpx.AsyncClient(**kwargs)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def invalidate_probe_cache(self) -> None:
        self._cached_probe = None

    async def health_probe(self, *, force: bool = False) -> ProbeResult:
        """Return 60s-cached health probe result."""
        now = time.monotonic()
        if not force and self._cached_probe is not None:
            ts, cached_res = self._cached_probe
            if (now - ts) < self.probe_ttl_s:
                return cached_res
        result = await self._probe()
        self._cached_probe = (now, result)
        return result

    async def _probe(self) -> ProbeResult:
        return ProbeResult(
            provider=self.provider_name,
            configured=self.configured,
            ok=self.configured,
            status="ok" if self.configured else "unconfigured",
            detail="configured" if self.configured else "API key missing",
        )

    def _sleep_backoff(self, attempt: int, retry_after_s: float | None = None) -> float:
        if retry_after_s is not None:
            return retry_after_s
        ceiling = self.base_backoff_s * (2**attempt)
        return random.uniform(ceiling * 0.5, ceiling)

    def _auth_headers(self) -> dict[str, str]:
        """Override in subclasses to supply auth headers without storing secrets in caller locals."""
        return {}

    def _auth_params(self) -> dict[str, Any]:
        """Override in subclasses to supply auth query params without storing secrets in caller locals."""
        return {}

    async def _send_http(
        self,
        client: httpx.AsyncClient,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None,
        params: dict[str, Any] | None,
        json_body: Any,
        data: dict[str, Any] | None,
        files: Any,
        timeout: httpx.Timeout,
        require_auth: bool,
    ) -> httpx.Response:
        merged_headers = {**self._auth_headers(), **(headers or {})} if require_auth else (headers or {})
        merged_params = {**self._auth_params(), **(params or {})} if require_auth else (params or {})
        return await client.request(
            method=method,
            url=path,
            headers=merged_headers,
            params=merged_params or None,
            json=json_body,
            data=data,
            files=files,
            timeout=timeout,
        )

    async def request_raw(
        self,
        method: str,
        path: str,
        *,
        idempotent: bool,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        data: dict[str, Any] | None = None,
        files: Any = None,
        require_auth: bool = True,
        timeout_s: float | None = None,
        retry_on_short_429_s: float = 0.0,
        deadline_s: float | None = None,
        request_weight: float = 1.0,
    ) -> tuple[httpx.Response, float]:
        """Execute an HTTP request with breaker, bucket, concurrency cap, budget, and retries."""
        if require_auth and not self.configured:
            raise ProviderError(
                provider=self.provider_name,
                code="unconfigured",
                message=f"{self.provider_name} API key is not configured.",
                secrets=self._secrets,
            )

        if not self.breaker.allow_request():
            raise ProviderError(
                provider=self.provider_name,
                code="circuit_open",
                message=f"{self.provider_name} circuit breaker is open.",
                retryable=True,
                secrets=self._secrets,
            )

        attempts = (1 + self.max_retries) if idempotent else 1
        client = self._get_client()
        deadline_at = (time.monotonic() + deadline_s) if deadline_s is not None else None

        def _remaining_timeout() -> httpx.Timeout:
            if deadline_at is None:
                return httpx.Timeout(timeout_s) if timeout_s is not None else self._timeout
            rem = deadline_at - time.monotonic()
            if rem <= 0.05:
                raise ProviderError(
                    provider=self.provider_name,
                    code="timeout",
                    message=f"{self.provider_name} request deadline exceeded.",
                    retryable=False,
                    secrets=self._secrets,
                )
            cap = min(rem, timeout_s) if timeout_s is not None else min(rem, self._timeout.read or rem)
            return httpx.Timeout(cap)

        last_error: ProviderError | None = None
        short_429_used = False
        transport_retry_used = False
        attempt = 0
        while attempt < attempts:
            if deadline_at is not None and time.monotonic() >= deadline_at:
                raise last_error or ProviderError(
                    provider=self.provider_name,
                    code="timeout",
                    message=f"{self.provider_name} request deadline exceeded.",
                    retryable=False,
                    secrets=self._secrets,
                )
            if self.token_bucket is not None:
                allowed, retry_wait = self.token_bucket.try_consume(request_weight)
                if not allowed:
                    raise ProviderError(
                        provider=self.provider_name,
                        code="rate_limited",
                        status_code=429,
                        retry_after_s=round(retry_wait, 1),
                        retryable=True,
                        message=(
                            f"{self.provider_name} rate limited; retry after {int(round(retry_wait))}s."
                        ),
                        secrets=self._secrets,
                    )
            if not self.budget.consume():
                raise ProviderError(
                    provider=self.provider_name,
                    code="budget_exceeded",
                    message=f"{self.provider_name} request budget exceeded.",
                    secrets=self._secrets,
                )

            req_timeout = _remaining_timeout()
            start = time.monotonic()
            try:
                async with self._semaphore:
                    resp = await self._send_http(
                        client,
                        method,
                        path,
                        headers=headers,
                        params=params,
                        json_body=json_body,
                        data=data,
                        files=files,
                        timeout=req_timeout,
                        require_auth=require_auth,
                    )
                latency_ms = round((time.monotonic() - start) * 1000.0, 2)
            except httpx.TimeoutException as exc:
                self.breaker.record_failure()
                last_error = ProviderError(
                    provider=self.provider_name,
                    code="timeout",
                    message=f"Request timed out: {exc}",
                    retryable=idempotent,
                    secrets=self._secrets,
                )
                if idempotent and attempt + 1 < attempts:
                    await asyncio.sleep(self._sleep_backoff(attempt))
                    attempt += 1
                    continue
                raise last_error from exc
            except httpx.HTTPError as exc:
                if (
                    isinstance(exc, (httpx.RemoteProtocolError, httpx.ConnectError))
                    and not transport_retry_used
                ):
                    transport_retry_used = True
                    await asyncio.sleep(0.05)
                    continue
                self.breaker.record_failure()
                last_error = ProviderError(
                    provider=self.provider_name,
                    code="http_error",
                    message=f"Transport error: {exc}",
                    retryable=idempotent,
                    secrets=self._secrets,
                )
                if idempotent and attempt + 1 < attempts:
                    await asyncio.sleep(self._sleep_backoff(attempt))
                    attempt += 1
                    continue
                raise last_error from exc

            if resp.status_code == 429:
                body_retry = parse_body_retry_after(resp.text, max_seconds=self.max_retry_after_s)
                hdr_retry = parse_retry_after(
                    resp.headers.get("Retry-After"),
                    max_seconds=self.max_retry_after_s,
                )
                retry_after = body_retry if body_retry is not None else hdr_retry
                if (
                    not short_429_used
                    and retry_on_short_429_s > 0
                    and body_retry is not None
                    and body_retry <= retry_on_short_429_s
                ):
                    short_429_used = True
                    await asyncio.sleep(min(body_retry + 0.1, retry_on_short_429_s + 0.15))
                    continue
                if self.count_429_as_failure:
                    self.breaker.record_failure()
                last_error = ProviderError(
                    provider=self.provider_name,
                    code="rate_limited",
                    status_code=429,
                    retry_after_s=retry_after,
                    retryable=idempotent,
                    message=f"Rate limited (429): {resp.text[:240]}",
                    secrets=self._secrets,
                )
                if idempotent and attempt + 1 < attempts:
                    sleep_s = self._sleep_backoff(attempt, retry_after)
                    if deadline_at is not None and (time.monotonic() + sleep_s) >= deadline_at:
                        raise last_error
                    await asyncio.sleep(sleep_s)
                    attempt += 1
                    continue
                raise last_error

            if resp.status_code >= 500:
                self.breaker.record_failure()
                last_error = ProviderError(
                    provider=self.provider_name,
                    code="http_error",
                    status_code=resp.status_code,
                    retryable=idempotent,
                    message=f"Upstream server error {resp.status_code}: {resp.text[:240]}",
                    secrets=self._secrets,
                )
                if idempotent and attempt + 1 < attempts:
                    await asyncio.sleep(self._sleep_backoff(attempt))
                    attempt += 1
                    continue
                raise last_error

            if resp.status_code >= 400:
                # 4xx (other than 429) indicates client/request error; do not trip breaker or retry
                raise ProviderError(
                    provider=self.provider_name,
                    code="http_error",
                    status_code=resp.status_code,
                    retryable=False,
                    message=f"HTTP {resp.status_code}: {resp.text[:240]}",
                    secrets=self._secrets,
                )

            self.breaker.record_success()
            return resp, latency_ms

        assert last_error is not None
        raise last_error

    async def request_json(
        self,
        method: str,
        path: str,
        *,
        idempotent: bool,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        data: dict[str, Any] | None = None,
        files: Any = None,
        require_auth: bool = True,
        timeout_s: float | None = None,
        retry_on_short_429_s: float = 0.0,
        deadline_s: float | None = None,
        request_weight: float = 1.0,
    ) -> tuple[dict[str, Any], float]:
        """Execute request_raw and safely decode JSON, raising invalid_response on bad JSON."""
        resp, latency_ms = await self.request_raw(
            method,
            path,
            idempotent=idempotent,
            headers=headers,
            params=params,
            json_body=json_body,
            data=data,
            files=files,
            require_auth=require_auth,
            timeout_s=timeout_s,
            retry_on_short_429_s=retry_on_short_429_s,
            deadline_s=deadline_s,
            request_weight=request_weight,
        )
        try:
            payload = resp.json()
        except ValueError as exc:
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                status_code=resp.status_code,
                message=f"Malformed JSON from {self.provider_name}: {exc}",
                secrets=self._secrets,
            ) from exc

        if not isinstance(payload, dict):
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                status_code=resp.status_code,
                message=f"Expected JSON object from {self.provider_name}, got {type(payload).__name__}.",
                secrets=self._secrets,
            )
        return payload, latency_ms
