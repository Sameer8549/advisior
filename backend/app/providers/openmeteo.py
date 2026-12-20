"""Open-Meteo async weather forecast & archive clients (isolated breakers, budgets & buckets)."""

from __future__ import annotations

import ssl
import time
from datetime import date
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.config import Settings
from app.providers.base import (
    BaseProviderClient,
    ProbeResult,
    ProviderError,
    ProviderResult,
    TokenBucket,
)


class OpenMeteoForecastData(BaseModel):
    latitude: float
    longitude: float
    timezone: str
    current: dict[str, Any] = Field(default_factory=dict)
    daily: dict[str, list[Any]] = Field(default_factory=dict)
    hourly: dict[str, list[Any]] = Field(default_factory=dict)


class OpenMeteoArchiveData(BaseModel):
    latitude: float
    longitude: float
    timezone: str
    daily: dict[str, list[Any]] = Field(default_factory=dict)


def _openmeteo_ssl_context() -> ssl.SSLContext:
    """Cap TLS at 1.2 to avoid carrier/middlebox TLS 1.3 handshake stalls on Windows."""
    ctx = ssl.create_default_context()
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def _archive_request_weight(start_date: str, end_date: str, daily: str) -> float:
    """Approximate Open-Meteo weighted call cost: max(1, vars/10) * max(1, days/14)."""
    try:
        days = max(1, (date.fromisoformat(end_date) - date.fromisoformat(start_date)).days + 1)
    except ValueError:
        days = 365
    var_count = max(1, len([v for v in daily.split(",") if v.strip()]))
    # Normalize conservatively so normal 30-year 1-var call (~783d/14=56) fits cleanly in 600/min bucket
    return round(max(1.0, var_count / 10.0) * min(60.0, max(1.0, days / 14.0)), 2)


class _OpenMeteoArchiveClient(BaseProviderClient):
    """Dedicated Open-Meteo historical archive client isolated from forecast traffic."""

    provider_name = "open_meteo_archive"

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        budget_limit: int | None = None,
        recovery_timeout_s: float = 30.0,
    ) -> None:
        super().__init__(
            base_url=settings.OPENMETEO_ARCHIVE_BASE_URL.rstrip("/"),
            api_key="",
            secrets=settings.secret_values(),
            timeout_s=min(max(settings.PROVIDER_TIMEOUT_SECONDS, 15.0), 18.0),
            max_concurrency=2,
            max_retries=1,
            max_retry_after_s=4.0,
            failure_threshold=5,
            recovery_timeout_s=recovery_timeout_s,
            probe_ttl_s=settings.PROVIDER_PROBE_TTL_SECONDS,
            budget_limit=budget_limit,
            count_429_as_failure=False,
            # Weighted free-tier cap: 600 units/minute (10 units/sec refill)
            token_bucket=TokenBucket(capacity=600.0, refill_per_second=10.0),
            transport=transport,
            verify=_openmeteo_ssl_context(),
        )

    @property
    def configured(self) -> bool:
        return True

    async def _probe(self) -> ProbeResult:
        return ProbeResult(
            provider=self.provider_name,
            configured=True,
            ok=self.breaker.allow_request(),
            status="ok" if self.breaker.allow_request() else "degraded",
            latency_ms=0.0,
            detail="Archive breaker state",
        )


class OpenMeteoClient(BaseProviderClient):
    """Async client for Open-Meteo Forecast (with isolated Archive sub-client)."""

    provider_name = "open_meteo"

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        budget_limit: int | None = None,
        archive_budget_limit: int | None = None,
        archive_recovery_timeout_s: float = 30.0,
    ) -> None:
        self._archive_base_url = settings.OPENMETEO_ARCHIVE_BASE_URL.rstrip("/")
        super().__init__(
            base_url=settings.OPENMETEO_BASE_URL,
            api_key="",
            secrets=settings.secret_values(),
            timeout_s=min(max(settings.PROVIDER_TIMEOUT_SECONDS, 10.0), 15.0),
            max_concurrency=6,
            max_retries=1,
            max_retry_after_s=3.0,
            failure_threshold=5,
            recovery_timeout_s=30.0,
            probe_ttl_s=settings.PROVIDER_PROBE_TTL_SECONDS,
            budget_limit=budget_limit,
            count_429_as_failure=False,
            token_bucket=TokenBucket(capacity=600.0, refill_per_second=10.0),
            transport=transport,
            verify=_openmeteo_ssl_context(),
        )
        self.archive = _OpenMeteoArchiveClient(
            settings,
            transport=transport,
            budget_limit=archive_budget_limit,
            recovery_timeout_s=archive_recovery_timeout_s,
        )

    @property
    def configured(self) -> bool:
        return True

    async def aclose(self) -> None:
        await self.archive.aclose()
        await super().aclose()

    async def forecast(
        self,
        latitude: float,
        longitude: float,
        *,
        forecast_days: int = 7,
        deadline_s: float | None = 15.0,
    ) -> ProviderResult[OpenMeteoForecastData]:
        """Fetch 7-day forecast with hourly precip, temp, wind, 5-depth soil moisture/temp, ET0."""
        payload, latency_ms = await self.request_json(
            "GET",
            "/forecast",
            idempotent=True,
            require_auth=False,
            deadline_s=deadline_s,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "current": (
                    "temperature_2m,soil_temperature_0cm,soil_temperature_6cm,"
                    "soil_temperature_18cm,soil_temperature_54cm,"
                    "soil_moisture_0_to_1cm,soil_moisture_1_to_3cm,"
                    "soil_moisture_3_to_9cm,soil_moisture_9_to_27cm,soil_moisture_27_to_81cm"
                ),
                "daily": (
                    "temperature_2m_max,temperature_2m_min,precipitation_sum,"
                    "precipitation_probability_max,wind_speed_10m_max,"
                    "et0_fao_evapotranspiration_sum"
                ),
                "hourly": (
                    "precipitation,temperature_2m,wind_speed_10m,"
                    "soil_moisture_0_to_1cm,soil_moisture_1_to_3cm,"
                    "soil_moisture_3_to_9cm,soil_moisture_9_to_27cm,soil_moisture_27_to_81cm,"
                    "soil_temperature_0cm,soil_temperature_6cm,"
                    "soil_temperature_18cm,soil_temperature_54cm,"
                    "et0_fao_evapotranspiration"
                ),
                "timezone": "auto",
                "forecast_days": forecast_days,
            },
        )
        if "daily" not in payload or "latitude" not in payload:
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Open-Meteo response missing 'daily' or 'latitude'.",
            )
        return ProviderResult(
            provider=self.provider_name,
            data=OpenMeteoForecastData(
                latitude=float(payload["latitude"]),
                longitude=float(payload["longitude"]),
                timezone=str(payload.get("timezone", "auto")),
                current=payload.get("current") or {},
                daily=payload.get("daily") or {},
                hourly=payload.get("hourly") or {},
            ),
            latency_ms=latency_ms,
        )

    async def archive_daily(
        self,
        latitude: float,
        longitude: float,
        *,
        start_date: str,
        end_date: str,
        daily: str = "precipitation_sum,et0_fao_evapotranspiration_sum",
        deadline_s: float | None = 18.0,
    ) -> ProviderResult[OpenMeteoArchiveData]:
        """Fetch historical archive daily variables via the isolated archive client."""
        weight = _archive_request_weight(start_date, end_date, daily)
        payload, latency_ms = await self.archive.request_json(
            "GET",
            "/archive",
            idempotent=True,
            require_auth=False,
            deadline_s=deadline_s,
            request_weight=weight,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "start_date": start_date,
                "end_date": end_date,
                "daily": daily,
                "timezone": "auto",
            },
        )
        if "daily" not in payload or "latitude" not in payload:
            raise ProviderError(
                provider=self.archive.provider_name,
                code="invalid_response",
                message="Open-Meteo archive response missing 'daily' or 'latitude'.",
            )
        return ProviderResult(
            provider=self.archive.provider_name,
            data=OpenMeteoArchiveData(
                latitude=float(payload["latitude"]),
                longitude=float(payload["longitude"]),
                timezone=str(payload.get("timezone", "auto")),
                daily=payload.get("daily") or {},
            ),
            latency_ms=latency_ms,
        )

    async def _probe(self) -> ProbeResult:
        start = time.monotonic()
        try:
            payload, latency = await self.request_json(
                "GET",
                "/forecast",
                idempotent=True,
                require_auth=False,
                deadline_s=6.0,
                params={
                    "latitude": 12.97,
                    "longitude": 77.59,
                    "current": "temperature_2m",
                    "forecast_days": 1,
                },
            )
            ok = "current" in payload or "latitude" in payload
            return ProbeResult(
                provider=self.provider_name,
                configured=True,
                ok=ok,
                status="ok" if ok else "degraded",
                latency_ms=latency,
                detail="Open-Meteo forecast reachable" if ok else "Unexpected probe response",
            )
        except ProviderError as exc:
            latency = round((time.monotonic() - start) * 1000.0, 2)
            return ProbeResult(
                provider=self.provider_name,
                configured=True,
                ok=False,
                status="unavailable",
                latency_ms=latency,
                detail=exc.message,
            )
