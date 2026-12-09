"""data.gov.in Agmarknet async client for daily mandi prices."""

from __future__ import annotations

import time
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.config import Settings
from app.providers.base import BaseProviderClient, ProbeResult, ProviderError, ProviderResult


class AgmarknetRecord(BaseModel):
    state: str = ""
    district: str = ""
    market: str = ""
    commodity: str = ""
    variety: str = ""
    grade: str = ""
    arrival_date: str = ""
    min_price: str = ""
    max_price: str = ""
    modal_price: str = ""


class AgmarknetPricesData(BaseModel):
    total: int = 0
    count: int = 0
    records: list[AgmarknetRecord] = Field(default_factory=list)


class AgmarknetClient(BaseProviderClient):
    """Async client for Agmarknet resource 9ef84268-d588-465a-a308-a864a43d0070 on data.gov.in."""

    provider_name = "agmarknet"

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        budget_limit: int | None = None,
    ) -> None:
        super().__init__(
            base_url=settings.AGMARKNET_BASE_URL,
            api_key=settings.DATA_GOV_IN_API_KEY,
            secrets=settings.secret_values(),
            timeout_s=settings.PROVIDER_TIMEOUT_SECONDS,
            max_concurrency=4,
            probe_ttl_s=settings.PROVIDER_PROBE_TTL_SECONDS,
            budget_limit=budget_limit,
            transport=transport,
        )

    async def fetch_prices(
        self,
        *,
        commodity: str | None = None,
        state: str | None = None,
        district: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> ProviderResult[AgmarknetPricesData]:
        """Query Agmarknet mandi prices (idempotent GET with api-key redaction)."""
        params: dict[str, Any] = {
            "api-key": self.api_key,
            "format": "json",
            "limit": limit,
            "offset": offset,
        }
        if commodity:
            params["filters[commodity]"] = commodity
        if state:
            params["filters[state]"] = state
        if district:
            params["filters[district]"] = district

        payload, latency_ms = await self.request_json(
            "GET",
            "",
            idempotent=True,
            params=params,
        )
        raw_records = payload.get("records")
        if not isinstance(raw_records, list):
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Agmarknet response missing 'records' list.",
                secrets=self._secrets,
            )
        records = [AgmarknetRecord.model_validate(r) for r in raw_records if isinstance(r, dict)]
        return ProviderResult(
            provider=self.provider_name,
            data=AgmarknetPricesData(
                total=int(payload.get("total", len(records))),
                count=len(records),
                records=records,
            ),
            latency_ms=latency_ms,
        )

    async def _probe(self) -> ProbeResult:
        if not self.configured:
            return ProbeResult(
                provider=self.provider_name,
                configured=False,
                ok=False,
                status="unconfigured",
                detail="DATA_GOV_IN_API_KEY not set",
            )
        start = time.monotonic()
        try:
            res = await self.fetch_prices(limit=1)
            return ProbeResult(
                provider=self.provider_name,
                configured=True,
                ok=True,
                status="ok",
                latency_ms=res.latency_ms,
                detail=f"Agmarknet reachable (total={res.data.total})",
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
