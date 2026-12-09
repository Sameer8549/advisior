"""Open-Meteo async weather forecast client (no API key required)."""

from __future__ import annotations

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
    daily: dict[str, list[Any]] = Field(default_factory=dict)
    hourly: dict[str, list[Any]] = Field(default_factory=dict)


class OpenMeteoClient(BaseProviderClient):
    """Async client for Open-Meteo Forecast API."""

    provider_name = "open_meteo"

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        budget_limit: int | None = None,
    ) -> None:
        super().__init__(
            base_url=settings.OPENMETEO_BASE_URL,
            api_key="",
            secrets=settings.secret_values(),
            timeout_s=settings.PROVIDER_TIMEOUT_SECONDS,
            max_concurrency=6,
            probe_ttl_s=settings.PROVIDER_PROBE_TTL_SECONDS,
            budget_limit=budget_limit,
            transport=transport,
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
        """Fetch daily weather and hourly soil moisture (idempotent GET)."""
        payload, latency_ms = await self.request_json(
            "GET",
            "/forecast",
            idempotent=True,
            require_auth=False,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "daily": (
                    "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max"
                ),
                "hourly": "soil_moisture_0_to_1cm,soil_moisture_1_to_3cm",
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
                daily=payload.get("daily") or {},
                hourly=payload.get("hourly") or {},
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
