"""data.gov.in Agmarknet async client for daily mandi prices."""

from __future__ import annotations

import ssl
import time
from typing import Annotated, Any
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, BeforeValidator, Field

from app.config import Settings
from app.providers.base import BaseProviderClient, ProbeResult, ProviderError, ProviderResult


def _agmarknet_ssl_context() -> ssl.SSLContext:
    """Cap TLS at 1.2 for NIC data.gov.in endpoints that drop Python OpenSSL TLS 1.3 ClientHello."""
    ctx = ssl.create_default_context()
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    return ctx


CoercedStr = Annotated[str, BeforeValidator(lambda v: "" if v is None else str(v))]


class AgmarknetRecord(BaseModel):
    state: CoercedStr = ""
    district: CoercedStr = ""
    market: CoercedStr = ""
    commodity: CoercedStr = ""
    variety: CoercedStr = ""
    grade: CoercedStr = ""
    arrival_date: CoercedStr = ""
    min_price: CoercedStr = ""
    max_price: CoercedStr = ""
    modal_price: CoercedStr = ""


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
        parsed = urlsplit(settings.AGMARKNET_BASE_URL)
        origin = (
            f"{parsed.scheme}://{parsed.netloc}"
            if parsed.scheme and parsed.netloc
            else settings.AGMARKNET_BASE_URL
        )
        self._resource_path = parsed.path or ""
        super().__init__(
            base_url=origin,
            api_key=settings.DATA_GOV_IN_API_KEY,
            secrets=settings.secret_values(),
            timeout_s=settings.PROVIDER_TIMEOUT_SECONDS,
            max_concurrency=4,
            probe_ttl_s=settings.PROVIDER_PROBE_TTL_SECONDS,
            budget_limit=budget_limit,
            transport=transport,
            verify=_agmarknet_ssl_context(),
            default_headers={
                "User-Agent": "Advisior/0.1 (crop-advisor)",
                "Accept": "application/json",
            },
        )

    def _auth_params(self) -> dict[str, Any]:
        return {"api-key": self.api_key}

    async def fetch_prices(
        self,
        *,
        commodity: str | None = None,
        state: str | None = None,
        district: str | None = None,
        arrival_date: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> ProviderResult[AgmarknetPricesData]:
        """Query Agmarknet mandi prices (idempotent GET with api-key redaction)."""
        params: dict[str, Any] = {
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
        if arrival_date:
            params["filters[arrival_date]"] = arrival_date

        payload, latency_ms = await self.request_json(
            "GET",
            self._resource_path,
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
            metadata={
                "resource_id": "9ef84268-d588-465a-a308-a864a43d0070",
                "historical_supported": False,
                "source_title": str(
                    payload.get(
                        "title",
                        "Current Daily Price of Various Commodities from Various Markets (Mandi)",
                    )
                ),
            },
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
