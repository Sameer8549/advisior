"""Unit and API tests for flag-gated CDSE Sentinel-2 L2A polygon NDVI endpoint."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.ndvi import (
    NDVI_EVALSCRIPT,
    NdviPolygonInput,
    NdviRequest,
    PolygonValidationError,
    compute_polygon_cache_key,
    fetch_polygon_ndvi,
    parse_cdse_statistics,
    reset_token_cache,
    validate_plot_polygon,
)

# ~1.2 ha square plot near Bengaluru (12.971–12.972 N, 77.594–77.595 E)
VALID_RING = [
    [77.594, 12.971],
    [77.595, 12.971],
    [77.595, 12.972],
    [77.594, 12.972],
    [77.594, 12.971],
]


def _make_settings(tmp_path: Path, **overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "DB_PATH": str(tmp_path / "ndvi_test.db"),
        "SATELLITE_NDVI_ENABLED": False,
        "CDSE_CLIENT_ID": "",
        "CDSE_CLIENT_SECRET": "",
        "WHATSAPP_ENABLED": False,
        "EXPERT_REVIEW_ENABLED": False,
        "SENTRY_ENABLED": False,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_validate_plot_polygon_accepts_valid_square() -> None:
    ring, area_ha = validate_plot_polygon(NdviPolygonInput(coordinates=[VALID_RING]))
    assert ring[0] == ring[-1]
    assert 1.0 < area_ha < 1.5


@pytest.mark.parametrize(
    "bad_ring,match",
    [
        # Open ring
        ([[77.594, 12.971], [77.595, 12.971], [77.595, 12.972], [77.594, 12.972]], "closed"),
        # Too tiny (<0.01 ha)
        (
            [
                [77.59400, 12.97100],
                [77.59405, 12.97100],
                [77.59405, 12.97105],
                [77.59400, 12.97105],
                [77.59400, 12.97100],
            ],
            "smaller than minimum",
        ),
        # Oversized (>25 ha)
        (
            [
                [77.50, 12.90],
                [77.52, 12.90],
                [77.52, 12.92],
                [77.50, 12.92],
                [77.50, 12.90],
            ],
            "exceeds maximum",
        ),
        # Self-intersecting bowtie
        (
            [
                [77.594, 12.971],
                [77.595, 12.972],
                [77.595, 12.971],
                [77.594, 12.972],
                [77.594, 12.971],
            ],
            "intersect",
        ),
        # Out of WGS84 bounds
        (
            [
                [181.0, 12.971],
                [181.001, 12.971],
                [181.001, 12.972],
                [181.0, 12.972],
                [181.0, 12.971],
            ],
            "WGS84",
        ),
    ],
)
def test_validate_plot_polygon_rejects_invalid(bad_ring: list[list[float]], match: str) -> None:
    with pytest.raises(PolygonValidationError, match=match):
        validate_plot_polygon(NdviPolygonInput(coordinates=[bad_ring]), max_area_ha=25.0)


def test_parse_cdse_statistics_preserves_cloud_gaps_without_interpolation() -> None:
    sample_payload = {
        "data": [
            {
                "interval": {"from": "2026-07-01T00:00:00Z", "to": "2026-07-06T00:00:00Z"},
                "outputs": {
                    "ndvi": {
                        "bands": {
                            "B0": {
                                "stats": {
                                    "min": 0.21,
                                    "max": 0.62,
                                    "mean": 0.44,
                                    "stDev": 0.08,
                                    "sampleCount": 80,
                                    "noDataCount": 20,
                                }
                            }
                        }
                    }
                },
            },
            {
                "interval": {"from": "2026-07-06T00:00:00Z", "to": "2026-07-11T00:00:00Z"},
                "outputs": {
                    "ndvi": {
                        "bands": {
                            "B0": {
                                "stats": {
                                    "min": 0.1,
                                    "max": 0.3,
                                    "mean": 0.2,
                                    "stDev": 0.05,
                                    "sampleCount": 25,
                                    "noDataCount": 75,
                                }
                            }
                        }
                    }
                },
            },
            {
                "interval": {"from": "2026-07-11T00:00:00Z", "to": "2026-07-16T00:00:00Z"},
                "outputs": {
                    "ndvi": {
                        "bands": {
                            "B0": {
                                "stats": {
                                    "sampleCount": 0,
                                    "noDataCount": 100,
                                    "mean": "NaN",
                                }
                            }
                        }
                    }
                },
            },
        ]
    }
    obs = parse_cdse_statistics(sample_payload, min_valid_ratio=0.5)
    assert len(obs) == 3

    # Clear pass
    assert obs[0].cloud_gap is False
    assert obs[0].ndvi_mean == pytest.approx(0.44)
    assert obs[0].valid_pixel_ratio == pytest.approx(0.8)

    # Mostly cloudy (<50% valid pixels) -> MUST be null gap
    assert obs[1].cloud_gap is True
    assert obs[1].ndvi_mean is None
    assert obs[1].valid_pixel_ratio == pytest.approx(0.25)

    # Completely cloudy -> MUST be null gap
    assert obs[2].cloud_gap is True
    assert obs[2].ndvi_mean is None
    assert obs[2].valid_pixels == 0


def test_evalscript_masks_scl_cloud_classes() -> None:
    for cls in ("3", "8", "9", "10", "11"):
        assert cls in NDVI_EVALSCRIPT
    assert "B08" in NDVI_EVALSCRIPT and "B04" in NDVI_EVALSCRIPT


@pytest.mark.asyncio
async def test_fetch_polygon_ndvi_caches_by_rounded_hash(tmp_path: Path) -> None:
    reset_token_cache()
    cfg = _make_settings(
        tmp_path,
        SATELLITE_NDVI_ENABLED=True,
        CDSE_CLIENT_ID="test-client-id",
        CDSE_CLIENT_SECRET="test-client-secret",
    )
    app = create_app(cfg)
    storage = app.state.storage
    calls = {"auth": 0, "stats": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if "openid-connect/token" in str(request.url):
            calls["auth"] += 1
            return httpx.Response(200, json={"access_token": "tok-123", "expires_in": 600})
        if "/api/v1/statistics" in str(request.url):
            calls["stats"] += 1
            body = json.loads(request.content.decode("utf-8"))
            assert body["input"]["data"][0]["type"] == "sentinel-2-l2a"
            assert "SCL" in body["aggregation"]["evalscript"]
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "interval": {"from": "2026-10-01T00:00:00Z", "to": "2026-10-06T00:00:00Z"},
                            "outputs": {
                                "ndvi": {
                                    "bands": {
                                        "B0": {
                                            "stats": {
                                                "min": 0.31,
                                                "max": 0.72,
                                                "mean": 0.54,
                                                "stDev": 0.09,
                                                "sampleCount": 90,
                                                "noDataCount": 10,
                                            }
                                        }
                                    }
                                }
                            },
                        },
                        {
                            "interval": {"from": "2026-10-06T00:00:00Z", "to": "2026-10-11T00:00:00Z"},
                            "outputs": {
                                "ndvi": {
                                    "bands": {
                                        "B0": {
                                            "stats": {"sampleCount": 10, "noDataCount": 90, "mean": 0.12}
                                        }
                                    }
                                }
                            },
                        },
                    ]
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    req = NdviRequest(
        polygon=NdviPolygonInput(coordinates=[VALID_RING]),
        seasons=2,
        end_date="2026-10-15",
    )

    first = await fetch_polygon_ndvi(req, settings=cfg, storage=storage, transport=transport)
    assert first.status == "ok"
    assert first.provenance.cached is False
    assert first.total_observations == 2
    assert first.cloud_gap_count == 1
    assert first.observations[0].ndvi_mean == pytest.approx(0.54)
    assert first.observations[1].ndvi_mean is None
    assert first.observations[1].cloud_gap is True
    assert "Satellite estimate, 10 m, cloud gaps shown" in first.provenance.label
    assert calls == {"auth": 1, "stats": 1}

    second = await fetch_polygon_ndvi(req, settings=cfg, storage=storage, transport=transport)
    assert second.provenance.cached is True
    assert calls == {"auth": 1, "stats": 1}


def test_router_flag_off_returns_404(tmp_path: Path) -> None:
    cfg = _make_settings(tmp_path, SATELLITE_NDVI_ENABLED=False)
    app = create_app(cfg)
    with TestClient(app) as client:
        flags_res = client.get("/v1/flags")
        assert flags_res.status_code == 200
        assert flags_res.json()["flags"]["satellite_ndvi_plot"] is False

        res = client.post(
            "/v1/field/ndvi",
            json={"polygon": {"type": "Polygon", "coordinates": [VALID_RING]}, "seasons": 2},
        )
        assert res.status_code == 404


def test_router_missing_creds_returns_503_honest_unavailable(tmp_path: Path) -> None:
    cfg = _make_settings(
        tmp_path,
        SATELLITE_NDVI_ENABLED=True,
        CDSE_CLIENT_ID="",
        CDSE_CLIENT_SECRET="",
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        res = client.post(
            "/v1/field/ndvi",
            json={"polygon": {"type": "Polygon", "coordinates": [VALID_RING]}, "seasons": 2},
        )
        assert res.status_code == 503
        assert "CDSE OAuth credentials" in res.json()["detail"]


def test_router_rejects_oversized_polygon_with_422(tmp_path: Path) -> None:
    cfg = _make_settings(tmp_path, SATELLITE_NDVI_ENABLED=True)
    app = create_app(cfg)
    big_ring = [[77.50, 12.90], [77.55, 12.90], [77.55, 12.95], [77.50, 12.95], [77.50, 12.90]]
    with TestClient(app) as client:
        res = client.post(
            "/v1/field/ndvi",
            json={"polygon": {"type": "Polygon", "coordinates": [big_ring]}, "seasons": 2},
        )
        assert res.status_code == 422


def test_polygon_cache_key_rounds_minor_jitter() -> None:
    ring_b = [[pt[0] + 0.000001, pt[1]] for pt in VALID_RING]
    k1 = compute_polygon_cache_key(VALID_RING, "2026-01-01", "2026-07-01")
    k2 = compute_polygon_cache_key(ring_b, "2026-01-01", "2026-07-01")
    assert k1 == k2
