"""Sentinel-2 L2A polygon NDVI service (CDSE Statistical API, honest cloud gaps)."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import time
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

from app.config import Settings

logger = logging.getLogger("advisior.ndvi")

EARTH_RADIUS_M = 6_378_137.0
MIN_PLOT_AREA_HA = 0.01
MAX_POLYGON_VERTICES = 50
MAX_SEASONS = 3
MIN_SEASONS = 1

# CDSE Sentinel Hub evalscript: pixel-level SCL cloud/shadow/snow masking before NDVI stats
NDVI_EVALSCRIPT = """//VERSION=3
function setup() {
  return {
    input: [{ bands: ["B04", "B08", "SCL", "dataMask"] }],
    output: [
      { id: "ndvi", bands: 1, sampleType: "FLOAT32" },
      { id: "dataMask", bands: 1 }
    ]
  };
}
const CLOUD_OR_BAD_SCL = new Set([0, 1, 3, 8, 9, 10, 11]);
function evaluatePixel(sample) {
  if (sample.dataMask === 0 || CLOUD_OR_BAD_SCL.has(sample.SCL)) {
    return { ndvi: [NaN], dataMask: [0] };
  }
  const denom = sample.B08 + sample.B04;
  if (denom === 0) {
    return { ndvi: [NaN], dataMask: [0] };
  }
  const ndvi = (sample.B08 - sample.B04) / denom;
  return { ndvi: [ndvi], dataMask: [1] };
}
"""


class NdviPolygonInput(BaseModel):
    """Strict GeoJSON Polygon input (single outer ring, WGS84 [lon, lat])."""

    type: Literal["Polygon"] = "Polygon"
    coordinates: list[list[list[float]]] = Field(..., min_length=1, max_length=1)


class NdviRequest(BaseModel):
    """POST /v1/field/ndvi request body (polygons never persisted to server DB)."""

    polygon: NdviPolygonInput
    seasons: int = Field(default=3, ge=MIN_SEASONS, le=MAX_SEASONS)
    end_date: str | None = Field(default=None, description="Optional ISO date YYYY-MM-DD")


class NdviObservation(BaseModel):
    """Single 5-day composited Sentinel-2 observation with explicit cloud-gap flag."""

    date: str
    interval_end: str
    ndvi_mean: float | None = None
    ndvi_min: float | None = None
    ndvi_max: float | None = None
    ndvi_stdev: float | None = None
    valid_pixels: int = 0
    no_data_pixels: int = 0
    valid_pixel_ratio: float = 0.0
    cloud_gap: bool = True


class NdviProvenance(BaseModel):
    """Data provenance & honesty metadata required on every NDVI response."""

    provider: str = "Copernicus Data Space Ecosystem (CDSE)"
    dataset: str = "Sentinel-2 L2A"
    resolution_m: int = 10
    cloud_mask: str = "SCL pixel mask (excludes classes 0, 1, 3, 8, 9, 10, 11)"
    label: str = "Satellite estimate, 10 m, cloud gaps shown"
    licence: str = "Copernicus Sentinel open data (attribution required)"
    url: str = "https://dataspace.copernicus.eu/"
    cached: bool = False
    fetched_at: str


class NdviResponse(BaseModel):
    """Response payload for POST /v1/field/ndvi."""

    status: Literal["ok", "unavailable"] = "ok"
    area_ha: float
    area_acres: float
    from_date: str
    to_date: str
    seasons: int
    total_observations: int
    cloud_gap_count: int
    observations: list[NdviObservation]
    provenance: NdviProvenance
    reason: str | None = None


class PolygonValidationError(ValueError):
    """Raised when a submitted polygon fails bounds, closure, simplicity, or area rules."""


def _ring_area_m2(ring: list[list[float]]) -> float:
    """Compute spherical-excess geodesic area in square metres for a closed WGS84 ring."""
    if len(ring) < 4:
        return 0.0
    total = 0.0
    n = len(ring) - 1
    for i in range(n):
        lon1 = math.radians(ring[i][0])
        lat1 = math.radians(ring[i][1])
        lon2 = math.radians(ring[i + 1][0])
        lat2 = math.radians(ring[i + 1][1])
        total += (lon2 - lon1) * (2.0 + math.sin(lat1) + math.sin(lat2))
    return abs(total * EARTH_RADIUS_M * EARTH_RADIUS_M / 2.0)


def _segments_intersect(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    """Check strict proper segment intersection (planar check for small plot rings)."""

    def _orient(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    o1 = _orient(a, b, c)
    o2 = _orient(a, b, d)
    o3 = _orient(c, d, a)
    o4 = _orient(c, d, b)
    if (o1 > 0 and o2 < 0 or o1 < 0 and o2 > 0) and (o3 > 0 and o4 < 0 or o3 < 0 and o4 > 0):
        return True
    return False


def validate_plot_polygon(
    polygon: NdviPolygonInput,
    *,
    max_area_ha: float = 25.0,
) -> tuple[list[list[float]], float]:
    """Validate GeoJSON Polygon and return (normalized_ring, area_ha)."""
    ring = polygon.coordinates[0]
    if len(ring) < 4:
        raise PolygonValidationError("Polygon ring must contain at least 4 positions (closed).")
    if len(ring) > MAX_POLYGON_VERTICES:
        raise PolygonValidationError(f"Polygon exceeds maximum {MAX_POLYGON_VERTICES} vertices.")

    normalized: list[list[float]] = []
    for pt in ring:
        if len(pt) < 2:
            raise PolygonValidationError("Each coordinate must have [lon, lat].")
        lon, lat = float(pt[0]), float(pt[1])
        if not (math.isfinite(lon) and math.isfinite(lat)):
            raise PolygonValidationError("Coordinates must be finite numbers.")
        if lon < -180.0 or lon > 180.0 or lat < -90.0 or lat > 90.0:
            raise PolygonValidationError("Coordinates out of WGS84 bounds.")
        normalized.append([lon, lat])

    if normalized[0] != normalized[-1]:
        raise PolygonValidationError("Polygon ring must be closed (first point == last point).")

    # Check non-adjacent edge self-intersections
    edge_count = len(normalized) - 1
    edges = [
        ((normalized[i][0], normalized[i][1]), (normalized[i + 1][0], normalized[i + 1][1]))
        for i in range(edge_count)
    ]
    for i in range(edge_count):
        for j in range(i + 1, edge_count):
            if j == i + 1 or (i == 0 and j == edge_count - 1):
                continue
            if _segments_intersect(edges[i][0], edges[i][1], edges[j][0], edges[j][1]):
                raise PolygonValidationError("Polygon edges must not intersect each other.")

    area_ha = _ring_area_m2(normalized) / 10_000.0
    if area_ha < MIN_PLOT_AREA_HA:
        raise PolygonValidationError(
            f"Plot area ({area_ha:.4f} ha) is smaller than minimum {MIN_PLOT_AREA_HA} ha."
        )
    if area_ha > max_area_ha:
        raise PolygonValidationError(
            f"Plot area ({area_ha:.2f} ha) exceeds maximum {max_area_ha:.1f} ha limit."
        )
    return normalized, round(area_ha, 4)


def compute_polygon_cache_key(ring: list[list[float]], from_date: str, to_date: str) -> str:
    """Compute privacy-preserving SHA-256 cache key (coords rounded to 5 decimals ~1.1 m)."""
    rounded = [[round(pt[0], 5), round(pt[1], 5)] for pt in ring]
    raw = json.dumps({"ring": rounded, "from": from_date, "to": to_date}, separators=(",", ":"))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"ndvi:cdse:{digest}:{from_date}:{to_date}"


def resolve_season_window(seasons: int, end_date_str: str | None = None) -> tuple[str, str]:
    """Return (from_date, to_date) spanning `seasons` × 180-day cropping windows."""
    if end_date_str:
        try:
            end_dt = date.fromisoformat(end_date_str)
        except ValueError as exc:
            raise PolygonValidationError("end_date must be ISO YYYY-MM-DD.") from exc
    else:
        end_dt = datetime.now(tz=UTC).date()
    span_days = int(seasons) * 180
    start_dt = end_dt - timedelta(days=span_days)
    return start_dt.isoformat(), end_dt.isoformat()


def parse_cdse_statistics(
    payload: dict[str, Any],
    *,
    min_valid_ratio: float = 0.5,
) -> list[NdviObservation]:
    """Parse CDSE Statistical API JSON preserving cloud gaps strictly as null/cloud_gap=true."""
    raw_items = payload.get("data")
    if not isinstance(raw_items, list):
        return []

    observations: list[NdviObservation] = []
    for entry in raw_items:
        interval = entry.get("interval") or {}
        from_iso = str(interval.get("from", ""))
        to_iso = str(interval.get("to", ""))
        obs_date = from_iso[:10] if len(from_iso) >= 10 else from_iso
        obs_end = to_iso[:10] if len(to_iso) >= 10 else to_iso
        if not obs_date:
            continue

        outputs = entry.get("outputs") or {}
        ndvi_band = ((outputs.get("ndvi") or {}).get("bands") or {}).get("B0") or {}
        stats = ndvi_band.get("stats") or {}

        sample_count = int(stats.get("sampleCount") or 0)
        no_data_count = int(stats.get("noDataCount") or 0)
        total = sample_count + no_data_count
        valid_ratio = (sample_count / total) if total > 0 else 0.0

        mean_val = stats.get("mean")
        min_val = stats.get("min")
        max_val = stats.get("max")
        stdev_val = stats.get("stDev")

        def _valid_num(v: Any) -> float | None:
            if v is None or isinstance(v, bool):
                return None
            try:
                f = float(v)
            except (TypeError, ValueError):
                return None
            if not math.isfinite(f):
                return None
            return round(max(-1.0, min(1.0, f)), 4)

        parsed_mean = _valid_num(mean_val)
        is_gap = (
            sample_count == 0
            or valid_ratio < min_valid_ratio
            or parsed_mean is None
        )

        if is_gap:
            observations.append(
                NdviObservation(
                    date=obs_date,
                    interval_end=obs_end or obs_date,
                    ndvi_mean=None,
                    ndvi_min=None,
                    ndvi_max=None,
                    ndvi_stdev=None,
                    valid_pixels=sample_count,
                    no_data_pixels=no_data_count,
                    valid_pixel_ratio=round(valid_ratio, 3),
                    cloud_gap=True,
                )
            )
        else:
            observations.append(
                NdviObservation(
                    date=obs_date,
                    interval_end=obs_end or obs_date,
                    ndvi_mean=parsed_mean,
                    ndvi_min=_valid_num(min_val),
                    ndvi_max=_valid_num(max_val),
                    ndvi_stdev=_valid_num(stdev_val),
                    valid_pixels=sample_count,
                    no_data_pixels=no_data_count,
                    valid_pixel_ratio=round(valid_ratio, 3),
                    cloud_gap=False,
                )
            )

    observations.sort(key=lambda item: item.date)
    return observations


_TOKEN_CACHE: dict[str, tuple[str, float]] = {}


def reset_token_cache() -> None:
    """Clear in-memory OAuth token cache (used in tests)."""
    _TOKEN_CACHE.clear()


async def _fetch_cdse_token(
    client: httpx.AsyncClient,
    settings: Settings,
) -> str:
    """Obtain or reuse a CDSE OAuth2 Bearer token without logging credentials."""
    cache_id = settings.CDSE_CLIENT_ID.strip()
    now = time.monotonic()
    cached = _TOKEN_CACHE.get(cache_id)
    if cached and cached[1] > now:
        return cached[0]

    resp = await client.post(
        settings.CDSE_AUTH_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": cache_id,
            "client_secret": settings.CDSE_CLIENT_SECRET.strip(),
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    resp.raise_for_status()
    body = resp.json()
    token = str(body.get("access_token") or "")
    if not token:
        raise RuntimeError("CDSE auth response did not include access_token.")
    expires_in = max(60, int(body.get("expires_in") or 600))
    _TOKEN_CACHE[cache_id] = (token, now + expires_in - 60)
    return token


async def fetch_polygon_ndvi(
    req: NdviRequest,
    *,
    settings: Settings,
    storage: Any = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> NdviResponse:
    """Validate polygon, check SQLite cache, query CDSE Statistical API, return NDVI series."""
    ring, area_ha = validate_plot_polygon(req.polygon, max_area_ha=settings.SATELLITE_NDVI_MAX_AREA_HA)
    area_acres = round(area_ha * 2.47105, 4)
    from_date, to_date = resolve_season_window(req.seasons, req.end_date)
    cache_key = compute_polygon_cache_key(ring, from_date, to_date)
    now_iso = datetime.now(tz=UTC).isoformat()

    # Check persistent SQLite cache first (protects CDSE 10,000 PU/mo quota)
    if storage is not None and hasattr(storage, "get_archive_cache"):
        cached = storage.get_archive_cache(cache_key, float(settings.SATELLITE_NDVI_CACHE_TTL_SECONDS))
        if cached is not None:
            payload_json, fetched_at, _age = cached
            parsed = NdviResponse.model_validate_json(payload_json)
            parsed.provenance.cached = True
            parsed.provenance.fetched_at = fetched_at
            return parsed

    if not settings.CDSE_CLIENT_ID.strip() or not settings.CDSE_CLIENT_SECRET.strip():
        return NdviResponse(
            status="unavailable",
            area_ha=area_ha,
            area_acres=area_acres,
            from_date=from_date,
            to_date=to_date,
            seasons=req.seasons,
            total_observations=0,
            cloud_gap_count=0,
            observations=[],
            provenance=NdviProvenance(cached=False, fetched_at=now_iso),
            reason="CDSE OAuth credentials (CDSE_CLIENT_ID / CDSE_CLIENT_SECRET) are not configured.",
        )

    cdse_body = {
        "input": {
            "bounds": {
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [ring],
                },
                "properties": {"crs": "http://www.opengis.net/def/crs/OGC/1.3/CRS84"},
            },
            "data": [
                {
                    "type": "sentinel-2-l2a",
                    "dataFilter": {"mosaickingOrder": "leastCC"},
                }
            ],
        },
        "aggregation": {
            "timeRange": {
                "from": f"{from_date}T00:00:00Z",
                "to": f"{to_date}T23:59:59Z",
            },
            "aggregationInterval": {"of": "P5D"},
            "resx": 0.0001,
            "resy": 0.0001,
            "evalscript": NDVI_EVALSCRIPT,
        },
        "calculations": {"default": {}},
    }

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(settings.PROVIDER_TIMEOUT_SECONDS),
        transport=transport,
    ) as client:
        token = await _fetch_cdse_token(client, settings)
        resp = await client.post(
            settings.CDSE_STATS_URL,
            json=cdse_body,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
        resp.raise_for_status()
        raw_stats = resp.json()

    observations = parse_cdse_statistics(
        raw_stats,
        min_valid_ratio=settings.SATELLITE_NDVI_MIN_VALID_RATIO,
    )
    gap_count = sum(1 for item in observations if item.cloud_gap)

    result = NdviResponse(
        status="ok",
        area_ha=area_ha,
        area_acres=area_acres,
        from_date=from_date,
        to_date=to_date,
        seasons=req.seasons,
        total_observations=len(observations),
        cloud_gap_count=gap_count,
        observations=observations,
        provenance=NdviProvenance(cached=False, fetched_at=now_iso),
    )

    if storage is not None and hasattr(storage, "set_archive_cache"):
        try:
            storage.set_archive_cache(cache_key, result.model_dump_json(), now_iso)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to cache NDVI response: %s", type(exc).__name__)

    return result
