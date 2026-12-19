"""Live parity tests comparing /v1/soil/estimate at 8 Karnataka points against ISRIC SoilGrids COGs."""

from __future__ import annotations

import os

import httpx
import pytest
import rasterio

from app.config import DATA_DIR
from app.services.soil_estimate import estimate_soil

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.environ.get("RUN_LIVE_TESTS", "1") == "0",
        reason="Live external ISRIC COG tests disabled by RUN_LIVE_TESTS=0",
    ),
]

KARNATAKA_POINTS: list[tuple[str, float, float]] = [
    ("Bengaluru", 12.9716, 77.5946),
    ("Dharwad", 15.4589, 75.0078),
    ("Mandya", 12.5218, 76.8951),
    ("Raichur", 16.2076, 77.3463),
    ("Belagavi", 15.8497, 74.4977),
    ("Kalaburagi", 17.3297, 76.8343),
    ("Hassan", 13.0072, 76.0962),
    ("Kolar", 13.1367, 78.1291),
]


def _fetch_direct_cog_india_slice(prop: str, depth: str, quantile: str) -> bytes:
    params = [
        ("map", f"/map/{prop}.map"),
        ("SERVICE", "WCS"),
        ("VERSION", "2.0.1"),
        ("REQUEST", "GetCoverage"),
        ("COVERAGEID", f"{prop}_{depth}_{quantile}"),
        ("FORMAT", "image/tiff"),
        ("SUBSET", "Long(68.0,97.5)"),
        ("SUBSET", "Lat(6.5,37.5)"),
        ("SUBSETTINGCRS", "http://www.opengis.net/def/crs/EPSG/0/4326"),
        ("OUTPUTCRS", "http://www.opengis.net/def/crs/EPSG/0/4326"),
        ("SCALESIZE", "Long(296),Lat(311)"),
    ]
    r = httpx.get("https://maps.isric.org/mapserv", params=params, timeout=45.0)
    r.raise_for_status()
    return r.content


def test_soilgrids_archive_under_20mb_and_matches_direct_cog_at_8_karnataka_points() -> None:
    npz_path = DATA_DIR / "soil" / "soilgrids_india_v1.npz"
    assert npz_path.is_file(), "Run scripts/build_soilgrids_india.py first"
    assert npz_path.stat().st_size <= 20 * 1024 * 1024

    mean_tif = _fetch_direct_cog_india_slice("phh2o", "0-5cm", "mean")
    q05_tif = _fetch_direct_cog_india_slice("phh2o", "0-5cm", "Q0.05")
    q95_tif = _fetch_direct_cog_india_slice("phh2o", "0-5cm", "Q0.95")

    with (
        rasterio.MemoryFile(mean_tif) as mf_m,
        mf_m.open() as src_m,
        rasterio.MemoryFile(q05_tif) as mf_05,
        mf_05.open() as src_05,
        rasterio.MemoryFile(q95_tif) as mf_95,
        mf_95.open() as src_95,
    ):
        for name, lat, lon in KARNATAKA_POINTS:
            est = estimate_soil(lat, lon)
            assert est.status == "ok", f"{name} returned {est.status}: {est.detail}"
            assert est.grid_lat is not None and est.grid_lon is not None
            assert est.distance_km is not None and est.distance_km <= 8.5
            assert len(est.depths) == 6
            assert est.suggested_soil is not None

            # Compare directly at sampled grid center against live ISRIC COG read
            raw_m = int(list(src_m.sample([(est.grid_lon, est.grid_lat)]))[0][0])
            raw_05 = int(list(src_05.sample([(est.grid_lon, est.grid_lat)]))[0][0])
            raw_95 = int(list(src_95.sample([(est.grid_lon, est.grid_lat)]))[0][0])

            ph_top = est.depths[0].properties["phh2o"]
            assert ph_top.mean == round(raw_m / 10.0, 2)
            assert ph_top.q05 == round(raw_05 / 10.0, 2)
            assert ph_top.q95 == round(raw_95 / 10.0, 2)
            assert ph_top.q05 <= ph_top.mean <= ph_top.q95

    # Coverage edges: ocean + outside India -> honest unavailable
    assert estimate_soil(10.0, 70.0).status == "unavailable"
    assert estimate_soil(50.0, 10.0).status == "unavailable"
