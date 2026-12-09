"""Agmarknet mandi prices and official MSP reference service (never feeds crop ranking)."""

from __future__ import annotations

import json
import math
import time
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from app.config import DATA_DIR, Settings
from app.providers.agmarknet import AgmarknetRecord
from app.providers.base import ProviderError
from app.providers.registry import ProviderRegistry
from app.schemas import (
    LangCode,
    MandiMarketsResponse,
    MandiPriceRecord,
    MandiPricesResponse,
    MspInfo,
    MspVariant,
)

MSP_PATH = DATA_DIR / "msp.json"
MARKETS_COORDS_PATH = DATA_DIR / "karnataka_markets.json"

DISTRICT_ALIASES: dict[str, list[str]] = {
    "bengaluru": ["Bengaluru", "Bangalore", "Bengaluru Rural", "Bengaluru South", "Bangalore Rural"],
    "mysuru": ["Mysuru", "Mysore"],
    "belagavi": ["Belagavi", "Belgaum"],
    "kalaburagi": ["Kalaburagi", "Gulbarga"],
    "mangaluru": ["Mangaluru", "Dakshina Kannada", "Mangalore"],
    "shivamogga": ["Shivamogga", "Shimoga"],
    "vijayapura": ["Vijayapura", "Bijapur"],
    "ballari": ["Ballari", "Bellary"],
    "tumakuru": ["Tumakuru", "Tumkur"],
}

LATEST_LABEL_BY_LOCALE: dict[LangCode, str] = {
    "en": "Latest price",
    "kn": "ಇತ್ತೀಚಿನ ಬೆಲೆ",
    "hi": "नवीनतम मूल्य",
    "te": "తాజా ధర",
    "ta": "சமீபத்திய விலை",
}

TREND_NOTE_BY_LOCALE: dict[LangCode, str] = {
    "en": "Latest arrival-date snapshot only; this Agmarknet API does not supply multi-day history.",
    "kn": "ಇತ್ತೀಚಿನ ಮಾರುಕಟ್ಟೆ ದಿನದ ಬೆಲೆ ಮಾತ್ರ; ಈ API ಬಹು-ದಿನದ ಇತಿಹಾಸವನ್ನು ನೀಡುವುದಿಲ್ಲ.",
    "hi": "केवल नवीनतम आवक तिथि का भाव; यह Agmarknet API बहु-दिवसीय इतिहास उपलब्ध नहीं कराता।",
    "te": "తాజా మార్కెట్ రోజు ధర మాత్రమే; ఈ Agmarknet API బహుళ-రోజుల చరిత్రను అందించదు.",
    "ta": "சமீபத்திய சந்தை நாள் விலை மட்டுமே; இந்த Agmarknet API பல நாள் வரலாற்றை வழங்காது.",
}


@lru_cache(maxsize=1)
def _load_msp_data() -> dict[str, Any]:
    if not MSP_PATH.is_file():
        return {}
    return json.loads(MSP_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_district_coords() -> dict[str, tuple[float, float]]:
    if not MARKETS_COORDS_PATH.is_file():
        return {}
    raw = json.loads(MARKETS_COORDS_PATH.read_text(encoding="utf-8"))
    out: dict[str, tuple[float, float]] = {}
    for key, val in raw.get("districts", {}).items():
        out[key.strip().lower()] = (float(val["lat"]), float(val["lon"]))
    return out


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


def resolve_commodity_aliases(query: str | None) -> tuple[str | None, list[str]]:
    """Return (crop_id_if_known, list_of_agmarknet_commodity_names)."""
    if not query or not query.strip():
        return None, []
    q = query.strip()
    q_low = q.lower()
    msp_data = _load_msp_data()
    mapping: dict[str, list[str]] = msp_data.get("crop_to_commodities", {})
    if q_low in mapping:
        return q_low, list(mapping[q_low])

    # Reverse search: raw Agmarknet commodity string -> matching crop_id
    for cid, aliases in mapping.items():
        for alias in aliases:
            if alias.lower() == q_low or q_low in alias.lower():
                return cid, [q]
    return None, [q]


def get_msp_for_crop(crop_id: str | None) -> MspInfo | None:
    """Return official MSP/FRP metadata (marked TODO-VERIFY) for a crop id."""
    if not crop_id:
        return None
    msp_data = _load_msp_data()
    entry = msp_data.get("crops", {}).get(crop_id.lower())
    if not entry:
        return None
    return MspInfo(
        crop_id=str(entry["crop_id"]),
        commodity_label=str(entry["commodity_label"]),
        season=str(entry["season"]),
        year=str(entry["year"]),
        unit=str(entry.get("unit", "INR/quintal")),
        msp=float(entry["msp"]),
        variants=[MspVariant.model_validate(v) for v in entry.get("variants", [])],
        price_type="FRP" if entry.get("price_type") == "FRP" else "MSP",
        source_url=str(entry["source_url"]),
        verification=str(entry.get("verification", "TODO-VERIFY")),
    )


def _to_float_or_none(raw: str) -> float | None:
    try:
        val = float(raw.strip())
        return round(val, 2)
    except (ValueError, AttributeError):
        return None


def _matches_district(record_district: str, query_district: str) -> bool:
    if not query_district.strip():
        return True
    q_low = query_district.strip().lower()
    r_low = record_district.strip().lower()
    if r_low == q_low:
        return True
    aliases = [a.lower() for a in DISTRICT_ALIASES.get(q_low, [])]
    return r_low in aliases


def _matches_commodity(record_comm: str, aliases: list[str]) -> bool:
    if not aliases:
        return True
    r_low = record_comm.strip().lower()
    for a in aliases:
        a_low = a.lower()
        if r_low == a_low or a_low in r_low or r_low in a_low:
            return True
    return False


def _record_distance_km(
    rec_district: str,
    ref_lat: float | None,
    ref_lon: float | None,
    coords_map: dict[str, tuple[float, float]],
) -> float | None:
    if ref_lat is None or ref_lon is None:
        return None
    d_low = rec_district.strip().lower()
    pt = coords_map.get(d_low)
    if pt is None:
        for canonical, aliases in DISTRICT_ALIASES.items():
            if d_low in [a.lower() for a in aliases] and canonical in coords_map:
                pt = coords_map[canonical]
                break
    if pt is None:
        return None
    return _haversine_km(ref_lat, ref_lon, pt[0], pt[1])


async def _fetch_state_or_filtered(
    *,
    state: str,
    district: str,
    commodity_filter: str | None,
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None,
) -> tuple[list[AgmarknetRecord], str, bool, float, str | None]:
    """Fetch Agmarknet records with 15-min TTL cache; return (records, fetched_at, cached, age, err)."""
    cache_key = (
        f"agmarknet:{state.strip().lower()}:{district.strip().lower()}:{(commodity_filter or '').lower()}"
    )
    ttl = float(settings.MANDI_CACHE_TTL_SECONDS)
    now = time.monotonic()

    if cache is not None and cache_key in cache:
        ts, payload = cache[cache_key]
        age = max(0.0, round(now - ts, 2))
        if age < ttl:
            records, fetched_at = payload
            return records, fetched_at, True, age, None

    try:
        res = await registry.agmarknet.fetch_prices(
            state=state.strip() or None,
            district=district.strip() or None,
            commodity=commodity_filter,
            limit=200,
        )
        fetched_at = res.fetched_at.isoformat()
        if cache is not None:
            cache[cache_key] = (now, (res.data.records, fetched_at))
        return res.data.records, fetched_at, False, 0.0, None
    except ProviderError as exc:
        return [], datetime.now(UTC).isoformat(), False, 0.0, exc.message


async def get_mandi_prices(
    *,
    state: str = "Karnataka",
    district: str = "",
    commodity: str = "",
    lat: float | None = None,
    lon: float | None = None,
    locale: LangCode = "en",
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None = None,
) -> MandiPricesResponse:
    """Fetch latest Agmarknet mandi prices + official MSP (never alters crop ranking)."""
    crop_id, mapped_commodities = resolve_commodity_aliases(commodity)
    msp_info = get_msp_for_crop(crop_id)
    trend_note = TREND_NOTE_BY_LOCALE.get(locale, TREND_NOTE_BY_LOCALE["en"])
    latest_label = LATEST_LABEL_BY_LOCALE.get(locale, "Latest price")

    if not registry.agmarknet.configured:
        return MandiPricesResponse(
            status="unavailable",
            state=state,
            district=district,
            query_commodity=commodity,
            mapped_commodities=mapped_commodities,
            msp=msp_info,
            trend_note=trend_note,
            fetched_at=datetime.now(UTC).isoformat(),
            detail="DATA_GOV_IN_API_KEY not configured",
        )

    # Query strategy:
    # - When a single non-mapped raw commodity is given, pass filters[commodity].
    # - When a district or crop_id (multiple Agmarknet commodity spellings) is queried, fetch
    #   by state (and canonical district if no alias ambiguity) to match variants cleanly.
    q_district_param = ""
    if district.strip():
        d_low = district.strip().lower()
        aliases = DISTRICT_ALIASES.get(d_low)
        q_district_param = aliases[0] if aliases else district.strip()

    q_comm_param = mapped_commodities[0] if len(mapped_commodities) == 1 and not crop_id else None

    raw_records, fetched_at, cached, age, err = await _fetch_state_or_filtered(
        state=state,
        district=q_district_param,
        commodity_filter=q_comm_param,
        registry=registry,
        settings=settings,
        cache=cache,
    )
    if err is not None:
        return MandiPricesResponse(
            status="unavailable",
            state=state,
            district=district,
            query_commodity=commodity,
            mapped_commodities=mapped_commodities,
            msp=msp_info,
            trend_note=trend_note,
            fetched_at=fetched_at,
            detail=err,
        )

    # If canonical district returned 0 and has alternate Agmarknet district spellings, check state batch
    if district.strip() and not raw_records and district.strip().lower() in DISTRICT_ALIASES:
        raw_records, fetched_at, cached, age, err = await _fetch_state_or_filtered(
            state=state,
            district="",
            commodity_filter=q_comm_param,
            registry=registry,
            settings=settings,
            cache=cache,
        )
        if err is not None:
            return MandiPricesResponse(
                status="unavailable",
                state=state,
                district=district,
                query_commodity=commodity,
                mapped_commodities=mapped_commodities,
                msp=msp_info,
                trend_note=trend_note,
                fetched_at=fetched_at,
                detail=err,
            )

    filtered = [
        rec
        for rec in raw_records
        if _matches_district(rec.district, district) and _matches_commodity(rec.commodity, mapped_commodities)
    ]

    coords_map = _load_district_coords()
    ref_lat, ref_lon = lat, lon
    if (ref_lat is None or ref_lon is None) and district.strip():
        d_pt = coords_map.get(district.strip().lower())
        if d_pt is not None:
            ref_lat, ref_lon = d_pt

    price_records: list[MandiPriceRecord] = []
    for rec in filtered:
        dist = _record_distance_km(rec.district, ref_lat, ref_lon, coords_map)
        price_records.append(
            MandiPriceRecord(
                state=rec.state,
                district=rec.district,
                market=rec.market,
                commodity=rec.commodity,
                variety=rec.variety,
                grade=rec.grade,
                arrival_date=rec.arrival_date,
                min_price=_to_float_or_none(rec.min_price),
                max_price=_to_float_or_none(rec.max_price),
                modal_price=_to_float_or_none(rec.modal_price),
                distance_km=dist,
                price_label=latest_label,
            )
        )

    price_records.sort(
        key=lambda r: (
            r.distance_km is None,
            r.distance_km if r.distance_km is not None else 1e9,
            r.market.lower(),
            r.commodity.lower(),
        )
    )

    return MandiPricesResponse(
        status="ok" if price_records else "empty",
        state=state,
        district=district,
        query_commodity=commodity,
        mapped_commodities=mapped_commodities,
        records=price_records,
        msp=msp_info,
        historical_supported=False,
        trend_note=trend_note,
        fetched_at=fetched_at,
        cached=cached,
        cache_age_seconds=age,
    )


async def get_mandi_markets(
    *,
    state: str = "Karnataka",
    district: str = "",
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None = None,
) -> MandiMarketsResponse:
    """Return distinct APMC market names reported by Agmarknet for the state/district."""
    if not registry.agmarknet.configured:
        return MandiMarketsResponse(
            status="unavailable",
            state=state,
            district=district,
            fetched_at=datetime.now(UTC).isoformat(),
            detail="DATA_GOV_IN_API_KEY not configured",
        )

    q_district = district.strip()
    raw_records, fetched_at, cached, age, err = await _fetch_state_or_filtered(
        state=state,
        district=q_district,
        commodity_filter=None,
        registry=registry,
        settings=settings,
        cache=cache,
    )
    if err is not None:
        return MandiMarketsResponse(
            status="unavailable",
            state=state,
            district=district,
            fetched_at=fetched_at,
            detail=err,
        )

    if q_district and not raw_records and q_district.lower() in DISTRICT_ALIASES:
        raw_records, fetched_at, cached, age, err = await _fetch_state_or_filtered(
            state=state,
            district="",
            commodity_filter=None,
            registry=registry,
            settings=settings,
            cache=cache,
        )
        if err is not None:
            return MandiMarketsResponse(
                status="unavailable",
                state=state,
                district=district,
                fetched_at=fetched_at,
                detail=err,
            )

    markets = sorted(
        {
            rec.market.strip()
            for rec in raw_records
            if rec.market.strip() and _matches_district(rec.district, q_district)
        }
    )
    return MandiMarketsResponse(
        status="ok" if markets else "empty",
        state=state,
        district=district,
        markets=markets,
        count=len(markets),
        fetched_at=fetched_at,
        cached=cached,
        cache_age_seconds=age,
    )
