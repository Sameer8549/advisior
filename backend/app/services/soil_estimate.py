"""Offline ISRIC SoilGrids 2.0 India grid lookup, USDA texture classifier & soil tile suggestion."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import numpy as np

from app.config import DATA_DIR
from app.schemas import (
    SoilEstimateResponse,
    SoilGridDepthEstimate,
    SoilGridQuantileValue,
    SoilTileCandidate,
    SoilType,
)

SOIL_DIR = DATA_DIR / "soil"
DEFAULT_GRID_PATH = SOIL_DIR / "soilgrids_india_v1.npz"
DEFAULT_META_PATH = SOIL_DIR / "soilgrids_india_v1_meta.json"
DEFAULT_MAPPING_PATH = DATA_DIR / "soil_type_mapping.json"

MAX_LAND_SNAP_KM = 22.0

ISRIC_ATTRIBUTION = (
    "SoilGrids 2.0 by ISRIC - World Soil Information (CC BY 4.0). "
    "Poggio, L., de Sousa, L. M., Batjes, N. H., Heuvelink, G. B. M., "
    "Kempen, B., Ribeiro, E., and Rossiter, D. (2021). SoilGrids 2.0: producing soil "
    "information for the globe with quantified spatial uncertainty. SOIL, 7, 217-240. "
    "https://doi.org/10.5194/soil-7-217-2021"
)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


@lru_cache(maxsize=4)
def _load_grid_bundle(
    grid_path_str: str,
    meta_path_str: str,
) -> tuple[dict[str, np.ndarray], dict[str, Any]] | None:
    gp = Path(grid_path_str)
    mp = Path(meta_path_str)
    if not gp.is_file() or not mp.is_file():
        return None
    import numpy as np

    npz = np.load(gp)
    arrays = {
        "data": np.asarray(npz["data"]),
        "lats": np.asarray(npz["lats"], dtype=np.float64),
        "lons": np.asarray(npz["lons"], dtype=np.float64),
        "land_mask": np.asarray(npz["land_mask"], dtype=bool),
    }
    meta = json.loads(mp.read_text(encoding="utf-8"))
    return arrays, meta


@lru_cache(maxsize=4)
def _load_mapping(mapping_path_str: str) -> dict[str, Any]:
    mp = Path(mapping_path_str)
    return json.loads(mp.read_text(encoding="utf-8"))


def classify_usda_texture(sand_pct: float, silt_pct: float, clay_pct: float) -> str:
    """Classify topsoil particle percentages into one of the 12 USDA soil texture classes."""
    total = sand_pct + silt_pct + clay_pct
    if total <= 0:
        return "Unknown"
    sand = (sand_pct / total) * 100.0
    silt = (silt_pct / total) * 100.0
    clay = (clay_pct / total) * 100.0

    if silt + 1.5 * clay < 15.0:
        return "Sand"
    if silt + 1.5 * clay >= 15.0 and silt + 2.0 * clay < 30.0:
        return "Loamy Sand"
    if (clay >= 7.0 and clay < 20.0 and sand > 52.0 and silt + 2.0 * clay >= 30.0) or (
        clay < 7.0 and silt < 50.0 and silt + 2.0 * clay >= 30.0
    ):
        return "Sandy Loam"
    if clay >= 7.0 and clay < 27.0 and silt >= 28.0 and silt < 50.0 and sand <= 52.0:
        return "Loam"
    if (silt >= 50.0 and clay >= 12.0 and clay < 27.0) or (silt >= 50.0 and silt < 80.0 and clay < 12.0):
        return "Silt Loam"
    if silt >= 80.0 and clay < 12.0:
        return "Silt"
    if clay >= 20.0 and clay < 35.0 and silt < 28.0 and sand > 45.0:
        return "Sandy Clay Loam"
    if clay >= 27.0 and clay < 40.0 and sand > 20.0 and sand <= 45.0:
        return "Clay Loam"
    if clay >= 27.0 and clay < 40.0 and sand <= 20.0:
        return "Silty Clay Loam"
    if clay >= 35.0 and sand > 45.0:
        return "Sandy Clay"
    if clay >= 40.0 and silt >= 40.0:
        return "Silty Clay"
    return "Clay"


def _range_score(val: float | None, ideal_min: float, ideal_max: float, tol: float) -> float:
    if val is None:
        return 0.5
    if ideal_min <= val <= ideal_max:
        return 1.0
    dist = (ideal_min - val) if val < ideal_min else (val - ideal_max)
    return max(0.0, 1.0 - dist / max(0.1, tol))


def _score_soil_tiles(
    *,
    topsoil_means: dict[str, float | None],
    uncertainty_spans: dict[str, float | None],
    texture_class: str,
    distance_km: float,
    mapping: dict[str, Any],
) -> tuple[SoilType, str, float, list[SoilTileCandidate], str]:
    profiles: dict[str, Any] = mapping.get("profiles", {})
    feat_map: dict[str, float | None] = {
        "clay_pct": topsoil_means.get("clay"),
        "sand_pct": topsoil_means.get("sand"),
        "silt_pct": topsoil_means.get("silt"),
        "cec_cmol_kg": topsoil_means.get("cec"),
        "phh2o": topsoil_means.get("phh2o"),
        "soc_g_kg": topsoil_means.get("soc"),
    }

    scored: list[tuple[str, float]] = []
    for soil_key, spec in profiles.items():
        criteria = spec.get("criteria", {})
        w_sum = 0.0
        val_sum = 0.0
        for feat_name, rule in criteria.items():
            w = float(rule.get("weight", 0.0))
            s = _range_score(
                feat_map.get(feat_name),
                float(rule["ideal_min"]),
                float(rule["ideal_max"]),
                float(rule["tol"]),
            )
            val_sum += w * s
            w_sum += w
        base = (val_sum / w_sum) if w_sum > 0 else 0.0
        preferred = spec.get("preferred_textures", [])
        if texture_class in preferred:
            base += 0.12
        scored.append((soil_key, round(min(1.0, base), 4)))

    scored.sort(key=lambda pair: pair[1], reverse=True)
    best_soil, best_score = scored[0]
    runner_up_score = scored[1][1] if len(scored) > 1 else 0.0
    margin = max(0.0, best_score - runner_up_score)

    # Penalize confidence honestly for SoilGrids 90% prediction interval uncertainty and grid offset
    ph_span = uncertainty_spans.get("phh2o") or 2.0
    clay_span = uncertainty_spans.get("clay") or 18.0
    unc_penalty = min(0.30, max(0.0, (ph_span - 1.5) * 0.06 + (clay_span - 12.0) * 0.008))
    dist_penalty = min(0.15, distance_km / 80.0)
    raw_conf = max(
        0.15,
        min(
            0.95,
            0.45 * best_score + 0.55 * min(1.0, margin * 3.0) - unc_penalty - dist_penalty,
        ),
    )
    conf_score = round(raw_conf, 2)
    if conf_score >= 0.72:
        conf_level = "high"
    elif conf_score >= 0.48:
        conf_level = "medium"
    else:
        conf_level = "low"

    candidates = [
        SoilTileCandidate(
            soil=soil_key,  # type: ignore[arg-type]
            score=round(sc, 3),
            confidence=("high" if sc >= 0.78 else ("medium" if sc >= 0.55 else "low")),
        )
        for soil_key, sc in scored[:3]
    ]

    ph_val = topsoil_means.get("phh2o")
    unc_text = (
        f"Global map suggests {texture_class.lower()} soil"
        f"{f' (mean pH {ph_val:.1f}, 90% interval width ~{ph_span:.1f})' if ph_val is not None else ''}; "
        f"confidence is {conf_level} because 250 m SoilGrids values vary at field scale "
        f"(~{distance_km:.1f} km cell offset)."
    )
    return best_soil, conf_level, conf_score, candidates, unc_text  # type: ignore[return-value]


def estimate_soil(
    lat: float,
    lon: float,
    *,
    grid_path: Path | None = None,
    meta_path: Path | None = None,
    mapping_path: Path | None = None,
) -> SoilEstimateResponse:
    """Return SoilGrids depth estimates and suggested soil tile for (lat, lon), never fabricating."""
    gp = grid_path or DEFAULT_GRID_PATH
    mp = meta_path or DEFAULT_META_PATH
    map_p = mapping_path or DEFAULT_MAPPING_PATH
    now_iso = datetime.now(UTC).isoformat()

    bundle = _load_grid_bundle(str(gp), str(mp))
    if bundle is None:
        return SoilEstimateResponse(
            status="unavailable",
            detail=(
                "Pre-sampled India SoilGrids archive is not present on this server; "
                "see docs/RUN_ON_LAPTOP.md."
            ),
            lat=lat,
            lon=lon,
            attribution=ISRIC_ATTRIBUTION,
            fetched_at=now_iso,
        )

    arrays, meta = bundle
    mapping = _load_mapping(str(map_p))
    lats = arrays["lats"]
    lons = arrays["lons"]
    land_mask = arrays["land_mask"]
    cube = arrays["data"]
    nodata = int(meta.get("nodata", -32768))

    bounds = meta.get("bounds", {})
    lat_min = float(bounds.get("lat_min", lats[0]))
    lat_max = float(bounds.get("lat_max", lats[-1]))
    lon_min = float(bounds.get("lon_min", lons[0]))
    lon_max = float(bounds.get("lon_max", lons[-1]))
    step_deg = float(meta.get("step_deg", 0.1))
    pad = step_deg * 0.6

    if lat < lat_min - pad or lat > lat_max + pad or lon < lon_min - pad or lon > lon_max + pad:
        return SoilEstimateResponse(
            status="unavailable",
            detail=f"Point ({lat:.2f}, {lon:.2f}) is outside India SoilGrids coverage.",
            lat=lat,
            lon=lon,
            grid_resolution_deg=step_deg,
            mapping_verification=str(mapping.get("verification", "TODO-VERIFY")),
            mapping_source=str(mapping.get("source", "")),
            attribution=str(meta.get("citation", ISRIC_ATTRIBUTION)),
            fetched_at=str(meta.get("built_at", now_iso)),
        )

    import numpy as np

    i0 = int(np.argmin(np.abs(lats - lat)))
    j0 = int(np.argmin(np.abs(lons - lon)))

    chosen_i, chosen_j = i0, j0
    if not bool(land_mask[i0, j0]):
        best_dist = float("inf")
        best_ij: tuple[int, int] | None = None
        for di in range(-2, 3):
            for dj in range(-2, 3):
                ni, nj = i0 + di, j0 + dj
                if 0 <= ni < len(lats) and 0 <= nj < len(lons) and bool(land_mask[ni, nj]):
                    d_km = _haversine_km(lat, lon, float(lats[ni]), float(lons[nj]))
                    if d_km < best_dist:
                        best_dist = d_km
                        best_ij = (ni, nj)
        if best_ij is None or best_dist > MAX_LAND_SNAP_KM:
            return SoilEstimateResponse(
                status="unavailable",
                detail="Location lies over water or unmapped surface outside SoilGrids soil coverage.",
                lat=lat,
                lon=lon,
                grid_resolution_deg=step_deg,
                mapping_verification=str(mapping.get("verification", "TODO-VERIFY")),
                mapping_source=str(mapping.get("source", "")),
                attribution=str(meta.get("citation", ISRIC_ATTRIBUTION)),
                fetched_at=str(meta.get("built_at", now_iso)),
            )
        chosen_i, chosen_j = best_ij

    g_lat = round(float(lats[chosen_i]), 4)
    g_lon = round(float(lons[chosen_j]), 4)
    dist_km = round(_haversine_km(lat, lon, g_lat, g_lon), 2)

    prop_specs: list[dict[str, Any]] = meta["properties"]
    depth_names: list[str] = meta["depths"]

    depths_out: list[SoilGridDepthEstimate] = []
    for di, depth_cm in enumerate(depth_names):
        props_map: dict[str, SoilGridQuantileValue] = {}
        for pi, pspec in enumerate(prop_specs):
            pid = str(pspec["id"])
            div = float(pspec["divisor"])
            unit = str(pspec["unit"])
            raw_m = int(cube[pi, di, 0, chosen_i, chosen_j])
            raw_05 = int(cube[pi, di, 1, chosen_i, chosen_j])
            raw_95 = int(cube[pi, di, 2, chosen_i, chosen_j])
            mean_v = round(raw_m / div, 2) if raw_m != nodata else None
            q05_v = round(raw_05 / div, 2) if raw_05 != nodata else None
            q95_v = round(raw_95 / div, 2) if raw_95 != nodata else None
            props_map[pid] = SoilGridQuantileValue(
                mean=mean_v,
                q05=q05_v,
                q95=q95_v,
                unit=unit,
                measured=False,
            )
        depths_out.append(SoilGridDepthEstimate(depth_cm=depth_cm, properties=props_map))

    # Topsoil 0-30 cm weighted average (0-5cm w=5, 5-15cm w=10, 15-30cm w=15)
    weights = (5.0, 10.0, 15.0)
    topsoil_means: dict[str, float | None] = {}
    uncertainty_spans: dict[str, float | None] = {}
    for pspec in prop_specs:
        pid = str(pspec["id"])
        num_m = 0.0
        den_m = 0.0
        num_span = 0.0
        den_span = 0.0
        for di, w in enumerate(weights):
            pv = depths_out[di].properties.get(pid)
            if pv and pv.mean is not None:
                num_m += w * pv.mean
                den_m += w
            if pv and pv.q05 is not None and pv.q95 is not None:
                num_span += w * max(0.0, pv.q95 - pv.q05)
                den_span += w
        topsoil_means[pid] = round(num_m / den_m, 2) if den_m > 0 else None
        uncertainty_spans[pid] = round(num_span / den_span, 2) if den_span > 0 else None

    sand_v = topsoil_means.get("sand") or 0.0
    silt_v = topsoil_means.get("silt") or 0.0
    clay_v = topsoil_means.get("clay") or 0.0
    tex_total = sand_v + silt_v + clay_v
    tex_class = classify_usda_texture(sand_v, silt_v, clay_v)
    topsoil_pct = (
        {
            "sand": round((sand_v / tex_total) * 100.0, 1),
            "silt": round((silt_v / tex_total) * 100.0, 1),
            "clay": round((clay_v / tex_total) * 100.0, 1),
        }
        if tex_total > 0
        else {}
    )

    suggested_soil, conf_level, conf_score, candidates, unc_text = _score_soil_tiles(
        topsoil_means=topsoil_means,
        uncertainty_spans=uncertainty_spans,
        texture_class=tex_class,
        distance_km=dist_km,
        mapping=mapping,
    )

    return SoilEstimateResponse(
        status="ok",
        notice="Estimated from a global map, not a lab test",
        lat=lat,
        lon=lon,
        grid_lat=g_lat,
        grid_lon=g_lon,
        distance_km=dist_km,
        grid_resolution_deg=step_deg,
        texture_class=tex_class,
        topsoil_texture_pct=topsoil_pct,
        suggested_soil=suggested_soil,
        confidence=conf_level,
        confidence_score=conf_score,
        uncertainty_summary=unc_text,
        alternatives=candidates,
        depths=depths_out,
        mapping_verification=str(mapping.get("verification", "TODO-VERIFY")),
        mapping_source=str(mapping.get("source", "")),
        attribution=str(meta.get("citation", ISRIC_ATTRIBUTION)),
        fetched_at=str(meta.get("built_at", now_iso)),
    )
