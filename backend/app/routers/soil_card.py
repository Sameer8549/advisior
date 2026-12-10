"""Soil Health Card parsing endpoint under /v1 (transient in-memory processing only)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Request, UploadFile

from app.schemas import LangCode, SoilCardParseResponse
from app.services.soil_card import parse_soil_card_image

router = APIRouter(prefix="/v1", tags=["soil-card"])


@router.post("/soil-card/parse", response_model=SoilCardParseResponse)
async def soil_card_parse(
    request: Request,
    file: Annotated[UploadFile, File(...)],
    lang: Annotated[LangCode | None, Form()] = None,
    lang_query: Annotated[LangCode, Query(alias="lang")] = "en",
) -> SoilCardParseResponse:
    """
    Parse an uploaded Soil Health Card image strictly in memory via Sarvam Vision.

    Images and card contents are never stored or logged; failures return fallback='manual'.
    """
    resolved_lang: LangCode = lang or lang_query
    image_bytes = await file.read()
    registry = request.app.state.providers
    return await parse_soil_card_image(
        image_bytes,
        filename=file.filename or "soil_card.jpg",
        content_type=file.content_type,
        lang=resolved_lang,
        registry=registry,
    )
