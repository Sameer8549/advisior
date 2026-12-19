"""Unit tests for SoilGrids India grid lookup, USDA texture, and /v1/soil/estimate."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from app.config import DATA_DIR, Settings
from app.main import create_app
from app.schemas import SoilTest
from app.services.soil_estimate import (
    DEFAULT_MAPPING_PATH,
    classify_usda_texture,
    estimate_soil,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _write_synthetic_soil_archive(tmp_path: Path) -> tuple[Path, Path]:
    """Create a deterministic mini NPZ archive (3 props order/meta matching real schema) for offline tests."""
    lats = np.array([12.0, 12.1, 12.2], dtype=np.float32)
    lons = np.array([77.0, 77.1, 77.2], dtype=np.float32)
    # Shapes: (8 props, 6 depths, 3 quantiles, 3 lat, 3 lon)
    cube = np.full((8, 6, 3, 3, 3), -32768, dtype=np.int16)
    land = np.zeros((3, 3), dtype=bool)

    # Cell (1, 1) -> (12.1, 77.1): Black soil signature (high clay 45%, high CEC 34, pH 7.4)
    land[1, 1] = True
    # phh2o(/10), sand(/10), silt(/10), clay(/10), soc(/10), nitrogen(/100), cec(/10), bdod(/100)
    vals_m = [74, 220, 330, 450, 120, 110, 340, 138]
    vals_05 = [62, 140, 220, 320, 70, 65, 240, 118]
    vals_95 = [84, 310, 440, 560, 190, 175, 430, 156]
    for di in range(6):
        for pi in range(8):
            cube[pi, di, 0, 1, 1] = vals_m[pi]
            cube[pi, di, 1, 1, 1] = vals_05[pi]
            cube[pi, di, 2, 1, 1] = vals_95[pi]

    # Cell (2, 2) -> (12.2, 77.2): Sandy soil signature (sand 82%, clay 8%, cec 6.5, pH 6.4)
    land[2, 2] = True
    s_m = [64, 820, 100, 80, 45, 40, 65, 155]
    s_05 = [52, 720, 40, 30, 20, 20, 35, 135]
    s_95 = [74, 910, 170, 140, 80, 75, 105, 172]
    for di in range(6):
        for pi in range(8):
            cube[pi, di, 0, 2, 2] = s_m[pi]
            cube[pi, di, 1, 2, 2] = s_05[pi]
            cube[pi, di, 2, 2, 2] = s_95[pi]

    gp = tmp_path / "soilgrids_test.npz"
    mp = tmp_path / "soilgrids_test_meta.json"
    np.savez_compressed(
        gp,
        data=cube,
        lats=lats,
        lons=lons,
        land_mask=land.astype(np.uint8),
        nodata=np.array([-32768], dtype=np.int16),
    )
    meta = {
        "version": "test-1",
        "built_at": "2026-12-19T00:00:00+00:00",
        "step_deg": 0.1,
        "bounds": {"lat_min": 12.0, "lat_max": 12.2, "lon_min": 77.0, "lon_max": 77.2},
        "nodata": -32768,
        "citation": "SoilGrids 2.0 test fixture",
        "properties": [
            {"id": "phh2o", "divisor": 10.0, "unit": "pH"},
            {"id": "sand", "divisor": 10.0, "unit": "%"},
            {"id": "silt", "divisor": 10.0, "unit": "%"},
            {"id": "clay", "divisor": 10.0, "unit": "%"},
            {"id": "soc", "divisor": 10.0, "unit": "g/kg"},
            {"id": "nitrogen", "divisor": 100.0, "unit": "g/kg"},
            {"id": "cec", "divisor": 10.0, "unit": "cmol(c)/kg"},
            {"id": "bdod", "divisor": 100.0, "unit": "kg/dm3"},
        ],
        "depths": ["0-5cm", "5-15cm", "15-30cm", "30-60cm", "60-100cm", "100-200cm"],
        "quantiles": ["mean", "Q0.05", "Q0.95"],
    }
    mp.write_text(json.dumps(meta), encoding="utf-8")
    return gp, mp


def test_mapping_config_has_todo_verify_and_source() -> None:
    cfg = json.loads(DEFAULT_MAPPING_PATH.read_text(encoding="utf-8"))
    assert cfg["verification"] == "TODO-VERIFY"
    assert "nbsslup" in cfg["source"]
    assert set(cfg["profiles"].keys()) == {"black", "red", "alluvial", "sandy", "laterite", "clay"}


def test_usda_texture_classifier_boundaries() -> None:
    assert classify_usda_texture(88.0, 7.0, 5.0) == "Sand"
    assert classify_usda_texture(42.0, 32.0, 26.0) == "Loam"
    assert classify_usda_texture(55.0, 20.0, 25.0) == "Sandy Clay Loam"
    assert classify_usda_texture(15.0, 72.0, 13.0) == "Silt Loam"
    assert classify_usda_texture(20.0, 30.0, 50.0) == "Clay"


def test_soil_estimate_depths_uncertainty_and_coverage_edges(tmp_path: Path) -> None:
    gp, mp = _write_synthetic_soil_archive(tmp_path)

    # Valid black soil point
    res = estimate_soil(12.10, 77.10, grid_path=gp, meta_path=mp)
    assert res.status == "ok"
    assert "global map" in res.notice.lower()
    assert res.suggested_soil == "black"
    assert res.texture_class == "Clay"
    assert len(res.depths) == 6
    assert [d.depth_cm for d in res.depths] == [
        "0-5cm",
        "5-15cm",
        "15-30cm",
        "30-60cm",
        "60-100cm",
        "100-200cm",
    ]
    for d in res.depths:
        assert set(d.properties.keys()) == {
            "phh2o",
            "sand",
            "silt",
            "clay",
            "soc",
            "nitrogen",
            "cec",
            "bdod",
        }
        for qv in d.properties.values():
            assert qv.q05 is not None and qv.mean is not None and qv.q95 is not None
            assert qv.q05 <= qv.mean <= qv.q95
            assert qv.measured is False

    # Sandy point
    sandy_res = estimate_soil(12.20, 77.20, grid_path=gp, meta_path=mp)
    assert sandy_res.status == "ok"
    assert sandy_res.suggested_soil == "sandy"
    assert sandy_res.texture_class == "Loamy Sand"

    # Outside bbox coverage edge -> honest unavailable
    outside = estimate_soil(45.0, 77.1, grid_path=gp, meta_path=mp)
    assert outside.status == "unavailable"
    assert outside.depths == []
    assert outside.suggested_soil is None

    # Missing archive -> honest unavailable
    missing = estimate_soil(12.1, 77.1, grid_path=tmp_path / "does_not_exist.npz", meta_path=mp)
    assert missing.status == "unavailable"


def test_soil_estimate_endpoint_and_recommendation_isolation(tmp_path: Path) -> None:
    cfg = Settings(_env_file=None, DB_PATH=str(tmp_path / "soil_ep.db"))
    app = create_app(settings=cfg)
    with TestClient(app) as client:
        # 1. Coverage edge outside India -> honest unavailable
        r_out = client.get("/v1/soil/estimate", params={"lat": 0.0, "lon": 0.0})
        assert r_out.status_code == 200
        assert r_out.json()["status"] == "unavailable"

        # 2. Invalid coords -> readable 422
        r_bad = client.get("/v1/soil/estimate", params={"lat": 120.0, "lon": 77.0})
        assert r_bad.status_code == 422

        # 3. Valid Bengaluru point (when pre-sampled grid exists on disk)
        if (DATA_DIR / "soil" / "soilgrids_india_v1.npz").is_file():
            r_blr = client.get("/v1/soil/estimate", params={"lat": 12.9716, "lon": 77.5946})
            assert r_blr.status_code == 200
            body = r_blr.json()
            assert body["status"] == "ok"
            assert len(body["depths"]) == 6
            assert body["suggested_soil"] in {"black", "red", "alluvial", "sandy", "laterite", "clay"}

            # 4. Ranking isolation check: SoilGrids must NEVER alter /v1/recommend scores
            r_rec = client.post(
                "/v1/recommend",
                json={
                    "soil": "red",
                    "season": "kharif",
                    "rain": "medium",
                    "water": "rainfed",
                    "locale": "en",
                    "lat": 12.9716,
                    "lon": 77.5946,
                },
            )
            r_rec_no_loc = client.post(
                "/v1/recommend",
                json={
                    "soil": "red",
                    "season": "kharif",
                    "rain": "medium",
                    "water": "rainfed",
                    "locale": "en",
                },
            )
            assert r_rec.status_code == 200 and r_rec_no_loc.status_code == 200
            scores_a = [(c["name"], c["score"]) for c in r_rec.json()["recommendations"]]
            scores_b = [(c["name"], c["score"]) for c in r_rec_no_loc.json()["recommendations"]]
            assert scores_a == scores_b

            # 5. Insights measured topsoil override vs global map label
            r_ins = client.post(
                "/v1/insights",
                json={
                    "crop_id": "ragi",
                    "lat": 12.9716,
                    "lon": 77.5946,
                    "state": "Karnataka",
                    "district": "Bengaluru",
                    "season": "kharif",
                    "soil": "red",
                    "soil_test": SoilTest(ph=5.9, oc=0.75).model_dump(exclude_none=True),
                },
            )
            assert r_ins.status_code == 200
            sp = r_ins.json()["soil_profile"]
            assert len(sp["soilgrids_depths"]) == 6
            top0 = sp["soilgrids_depths"][0]["properties"]
            assert top0["phh2o"]["measured"] is True
            assert top0["phh2o"]["mean"] == 5.9
            assert top0["soc"]["measured"] is True
            assert top0["soc"]["mean"] == 7.5  # 0.75% OC * 10 = 7.5 g/kg
            subsoil = sp["soilgrids_depths"][4]["properties"]
            assert subsoil["phh2o"]["measured"] is False
            assert subsoil["phh2o"]["q05"] is not None

    # 6. Attribution document check
    lic = (REPO_ROOT / "docs" / "LICENSES.md").read_text(encoding="utf-8")
    assert "Poggio" in lic
    assert "10.5194/soil-7-217-2021" in lic
