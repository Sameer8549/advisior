"""Open-Meteo async weather forecast client (no API key required)."""

from __future__ import annotations

import ssl
import time
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.config import Settings
from app.providers.base import BaseProviderClient, ProbeResult, ProviderError, ProviderResult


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


class OpenMeteoClient(BaseProviderClient):
    """Async client for Open-Meteo Forecast and Historical Archive APIs."""

    provider_name = "open_meteo"

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        budget_limit: int | None = None,
    ) -> None:
        self._archive_base_url = settings.OPENMETEO_ARCHIVE_BASE_URL.rstrip("/")
        super().__init__(
            base_url=settings.OPENMETEO_BASE_URL,
            api_key="",
            secrets=settings.secret_values(),
            timeout_s=max(settings.PROVIDER_TIMEOUT_SECONDS, 25.0),
            max_concurrency=6,
            probe_ttl_s=settings.PROVIDER_PROBE_TTL_SECONDS,
            budget_limit=budget_limit,
            transport=transport,
            verify=_openmeteo_ssl_context(),
        )

    @property
    def configured(self) -> bool:
        return True

    async def forecast(
        self,
        latitude: float,
        longitude: float,
        *,
        forecast_days: int = 7,
    ) -> ProviderResult[OpenMeteoForecastData]:
        """Fetch 7-day forecast with hourly precip, temp, wind, 5-depth soil moisture/temp, ET0."""
        payload, latency_ms = await self.request_json(
            "GET",
            "/forecast",
            idempotent=True,
            require_auth=False,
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
    ) -> ProviderResult[OpenMeteoArchiveData]:
        """Fetch historical archive daily variables (idempotent GET)."""
        payload, latency_ms = await self.request_json(
            "GET",
            f"{self._archive_base_url}/archive",
            idempotent=True,
            require_auth=False,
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
                provider=self.provider_name,
                code="invalid_response",
                message="Open-Meteo archive response missing 'daily' or 'latitude'.",
            )
        return ProviderResult(
            provider=self.provider_name,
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
