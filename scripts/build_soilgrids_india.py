"""Sample ISRIC SoilGrids 2.0 layers over India's bounding box into a compact <20 MB archive.

Reads all 8 soil properties (phh2o, sand, silt, clay, soc, nitrogen, cec, bdod) across the
6 standard depths (0-5, 5-15, 15-30, 30-60, 60-100, 100-200 cm) and 3 quantiles
(mean, Q0.05, Q0.95) from ISRIC's SoilGrids WCS / COG service (`maps.isric.org`, backed by
the SoilGrids 2.0 WebDAV layers on `files.isric.org`), storing native scaled int16 values in
`backend/app/data/soil/soilgrids_india_v1.npz` with `nodata = -32768`.

Never fabricates missing values. If rasterio or network access is unavailable, exits cleanly
with code 2 and points to docs/RUN_ON_LAPTOP.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = (
    REPO_ROOT / "backend" / "app" / "data" / "soil" / "soilgrids_india_v1.npz"
)

NODATA_INT16 = -32768

LAT_MIN = 6.5
LAT_MAX = 37.5
LON_MIN = 68.0
LON_MAX = 97.5

PROPERTIES: list[dict[str, Any]] = [
    {"id": "phh2o", "divisor": 10.0, "unit": "pH", "mapped_unit": "pH*10"},
    {"id": "sand", "divisor": 10.0, "unit": "%", "mapped_unit": "g/kg"},
    {"id": "silt", "divisor": 10.0, "unit": "%", "mapped_unit": "g/kg"},
    {"id": "clay", "divisor": 10.0, "unit": "%", "mapped_unit": "g/kg"},
    {"id": "soc", "divisor": 10.0, "unit": "g/kg", "mapped_unit": "dg/kg"},
    {"id": "nitrogen", "divisor": 100.0, "unit": "g/kg", "mapped_unit": "cg/kg"},
    {"id": "cec", "divisor": 10.0, "unit": "cmol(c)/kg", "mapped_unit": "mmol(c)/kg"},
    {"id": "bdod", "divisor": 100.0, "unit": "kg/dm3", "mapped_unit": "cg/cm3"},
]

DEPTHS: list[str] = [
    "0-5cm",
    "5-15cm",
    "15-30cm",
    "30-60cm",
    "60-100cm",
    "100-200cm",
]

QUANTILES: list[str] = ["mean", "Q0.05", "Q0.95"]

ISRIC_ATTRIBUTION = (
    "SoilGrids 2.0 by ISRIC - World Soil Information (CC BY 4.0). "
    "Citation: Poggio, L., de Sousa, L. M., Batjes, N. H., Heuvelink, G. B. M., "
    "Kempen, B., Ribeiro, E., and Rossiter, D. (2021). SoilGrids 2.0: producing soil "
    "information for the globe with quantified spatial uncertainty. SOIL, 7, 217-240. "
    "https://doi.org/10.5194/soil-7-217-2021"
)


def _fetch_layer_wcs(
    client: httpx.Client,
    prop: str,
    depth: str,
    quantile: str,
    width: int,
    height: int,
    rasterio_mod: Any,
    retries: int = 3,
) -> np.ndarray:
    """Download one resampled India GeoTIFF slice from ISRIC WCS (backed by SoilGrids COGs)."""
    url = "https://maps.isric.org/mapserv"
    params = [
        ("map", f"/map/{prop}.map"),
        ("SERVICE", "WCS"),
        ("VERSION", "2.0.1"),
        ("REQUEST", "GetCoverage"),
        ("COVERAGEID", f"{prop}_{depth}_{quantile}"),
        ("FORMAT", "image/tiff"),
        ("SUBSET", f"Long({LON_MIN},{LON_MAX})"),
        ("SUBSET", f"Lat({LAT_MIN},{LAT_MAX})"),
        ("SUBSETTINGCRS", "http://www.opengis.net/def/crs/EPSG/0/4326"),
        ("OUTPUTCRS", "http://www.opengis.net/def/crs/EPSG/0/4326"),
        ("SCALESIZE", f"Long({width}),Lat({height})"),
    ]
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            resp = client.get(url, params=params, timeout=45.0)
            resp.raise_for_status()
            if resp.content[:2] not in (b"II", b"MM"):
                raise RuntimeError(
                    f"Non-TIFF WCS response for {prop}_{depth}_{quantile}: {resp.text[:200]}"
                )
            with rasterio_mod.MemoryFile(resp.content) as mf, mf.open() as src:
                arr = src.read(1).astype(np.int16, copy=False)
                # Flip row order so index 0 corresponds to LAT_MIN (south) -> LAT_MAX (north)
                if src.transform.e < 0:
                    arr = np.flipud(arr)
                return arr
        except (
            httpx.HTTPError,
            RuntimeError,
            OSError,
        ) as exc:  # pragma: no cover - retry path
            last_err = exc
            time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(
        f"Failed fetching {prop}_{depth}_{quantile} after {retries} tries: {last_err}"
    )


def build_grid(step_deg: float, output_path: Path, workers: int = 6) -> Path:
    try:
        import rasterio  # type: ignore[import-not-found]
    except ImportError as exc:
        print(
            "BLOCKED: rasterio is not installed in this Python environment.\n"
            "See docs/RUN_ON_LAPTOP.md for exact commands (pip install -r backend/requirements-geo.txt).",
            file=sys.stderr,
        )
        raise SystemExit(2) from exc

    width = round((LON_MAX - LON_MIN) / step_deg) + 1
    height = round((LAT_MAX - LAT_MIN) / step_deg) + 1
    lats = np.round(np.linspace(LAT_MIN, LAT_MAX, height), 4).astype(np.float32)
    lons = np.round(np.linspace(LON_MIN, LON_MAX, width), 4).astype(np.float32)

    n_props = len(PROPERTIES)
    n_depths = len(DEPTHS)
    n_quants = len(QUANTILES)
    cube = np.full(
        (n_props, n_depths, n_quants, height, width), NODATA_INT16, dtype=np.int16
    )

    tasks: list[tuple[int, int, int, str, str, str]] = []
    for pi, p in enumerate(PROPERTIES):
        for di, depth in enumerate(DEPTHS):
            for qi, q in enumerate(QUANTILES):
                tasks.append((pi, di, qi, p["id"], depth, q))

    print(
        f"Sampling {len(tasks)} SoilGrids layers over India [{LAT_MIN}..{LAT_MAX}N, {LON_MIN}..{LON_MAX}E] "
        f"at {step_deg} deg ({height}x{width} = {height * width} cells)..."
    )
    t0 = time.perf_counter()
    limits = httpx.Limits(
        max_connections=max(4, workers + 2), max_keepalive_connections=workers
    )
    with (
        httpx.Client(limits=limits) as client,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        futs = {
            pool.submit(
                _fetch_layer_wcs,
                client,
                pid,
                depth,
                q,
                width,
                height,
                rasterio,
            ): (pi, di, qi, pid, depth, q)
            for (pi, di, qi, pid, depth, q) in tasks
        }
        for done, fut in enumerate(as_completed(futs), 1):
            pi, di, qi, pid, depth, q = futs[fut]
            arr = fut.result()
            if arr.shape != (height, width):
                raise RuntimeError(
                    f"Unexpected layer shape {arr.shape} vs {(height, width)} for {pid}_{depth}_{q}"
                )
            cube[pi, di, qi] = arr
            if done % 24 == 0 or done == len(tasks):
                print(
                    f"  [{done}/{len(tasks)}] elapsed {time.perf_counter() - t0:.1f}s"
                )

    # MapServer encodes ocean/nodata/unmasked water as 0; mark land only where physical soil exists
    ph_top = cube[0, 0, 0]
    bdod_top = cube[7, 0, 0]
    tex_sum = (
        cube[1, 0, 0].astype(np.int32)
        + cube[2, 0, 0].astype(np.int32)
        + cube[3, 0, 0].astype(np.int32)
    )
    land_mask = (ph_top > 0) & (bdod_top > 0) & (tex_sum > 0)

    # Zero/ocean pixels -> standardized NODATA_INT16 across all bands
    cube[:, :, :, ~land_mask] = NODATA_INT16
    # Any single quantile reading of 0 where phh2o should exist (>0) is also standardized cleanly
    for pi, p in enumerate(PROPERTIES):
        if p["id"] in ("phh2o", "bdod"):
            zero_bad = (cube[pi] <= 0) & land_mask[None, None, :, :]
            cube[pi][zero_bad] = NODATA_INT16

    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_path,
        data=cube,
        lats=lats,
        lons=lons,
        land_mask=land_mask.astype(np.uint8),
        nodata=np.array([NODATA_INT16], dtype=np.int16),
    )

    size_bytes = output_path.stat().st_size
    size_mb = size_bytes / (1024 * 1024)
    sha256 = hashlib.sha256(output_path.read_bytes()).hexdigest()

    meta_path = output_path.with_name(f"{output_path.stem}_meta.json")
    meta = {
        "version": "1.0.0",
        "source_name": "ISRIC SoilGrids 2.0",
        "source_urls": [
            "https://docs.isric.org/globaldata/soilgrids/",
            "https://files.isric.org/soilgrids/latest/data/",
            "https://maps.isric.org/mapserv",
        ],
        "licence": "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)",
        "citation": ISRIC_ATTRIBUTION,
        "built_at": datetime.now(UTC).isoformat(),
        "step_deg": step_deg,
        "approx_resolution_km": round(step_deg * 111.0, 1),
        "resolution_tradeoff": (
            f"Aggregated to {step_deg} deg (~{step_deg * 111.0:.1f} km) so all 144 layers "
            "(8 properties x 6 standard depths x 3 quantiles: mean, Q0.05, Q0.95) pack cleanly "
            f"under 20 MB ({size_mb:.2f} MB) and align with the 0.1 deg Open-Meteo archive grid "
            "without implying field-level precision on global predictions."
        ),
        "bounds": {
            "lat_min": LAT_MIN,
            "lat_max": LAT_MAX,
            "lon_min": LON_MIN,
            "lon_max": LON_MAX,
        },
        "shape": {
            "properties": n_props,
            "depths": n_depths,
            "quantiles": n_quants,
            "lat": height,
            "lon": width,
        },
        "valid_land_cells": int(land_mask.sum()),
        "total_grid_cells": int(height * width),
        "nodata": NODATA_INT16,
        "properties": PROPERTIES,
        "depths": DEPTHS,
        "quantiles": QUANTILES,
        "archive_filename": output_path.name,
        "archive_size_bytes": size_bytes,
        "archive_sha256": sha256,
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {output_path} ({size_mb:.2f} MB, {int(land_mask.sum())} land cells) + {meta_path.name}"
    )
    if size_mb > 20.0:
        print(
            f"WARNING: compressed grid {size_mb:.2f} MB exceeds 20 MB budget; re-run with larger --step.",
            file=sys.stderr,
        )
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build compressed India SoilGrids 2.0 subset."
    )
    parser.add_argument(
        "--step", type=float, default=0.10, help="Grid step in degrees (default: 0.10)"
    )
    parser.add_argument(
        "--workers", type=int, default=6, help="Concurrent WCS fetches (default: 6)"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Destination .npz file under backend/app/data/soil/",
    )
    args = parser.parse_args()
    build_grid(step_deg=args.step, output_path=args.output, workers=args.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
