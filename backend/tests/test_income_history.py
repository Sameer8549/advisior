"""Unit tests for historical gross crop income bands ("what past seasons paid")."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from app.schemas import YieldYearPoint
from app.services.income_history import (
    ACRE_TO_HA,
    HA_TO_ACRE,
    compute_income_history,
    map_yield_year_to_msp_label,
    round_nearest_100,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "app" / "data"
YIELD_DIR = DATA_DIR / "yield"


def _load_real_district_series(crop_id: str, state: str, district: str, season: str) -> list[YieldYearPoint]:
    doc = json.loads((YIELD_DIR / f"{crop_id}.json").read_text(encoding="utf-8"))
    pts = doc["records_by_state"][state][district][season]
    return [
        YieldYearPoint(
            year=int(p["year"]),
            yield_kg_ha=float(p["yield_kg_ha"]),
            area_ha=float(p["area_ha"]),
            production_tonnes=float(p["production_tonnes"]),
        )
        for p in pts
    ]


def test_unit_conversion_and_rounding_exact() -> None:
    assert abs(HA_TO_ACRE - 2.47105381) < 1e-8
    assert abs(ACRE_TO_HA - 0.40468564224) < 1e-9
    assert round_nearest_100(12449) == 12400
    assert round_nearest_100(12451) == 12500
    assert round_nearest_100(0) == 0


def test_season_year_alignment_mapping() -> None:
    lbl_k, note_k = map_yield_year_to_msp_label(2014, "kharif")
    assert lbl_k == "2014-15"
    assert "Kharif Marketing Season" in note_k

    lbl_r, note_r = map_yield_year_to_msp_label(2014, "rabi")
    assert lbl_r == "2014-15"
    assert "harvested Mar-May 2015" in note_r

    lbl_w, note_w = map_yield_year_to_msp_label(2013, "whole_year")
    assert lbl_w == "2013-14"
    assert "sugar/crop season" in note_w


def test_hand_calculated_three_crops_and_districts() -> None:
    msp_doc = json.loads((DATA_DIR / "msp_history.json").read_text(encoding="utf-8"))
    wpi_doc = json.loads((DATA_DIR / "wpi_india.json").read_text(encoding="utf-8"))
    wpi = wpi_doc["values"]

    cases = [
        ("ragi", "KARNATAKA", "TUMAKURU", "kharif"),
        ("maize", "KARNATAKA", "BELAGAVI", "kharif"),
        ("groundnut", "KARNATAKA", "DHARWAD", "kharif"),
    ]
    for crop_id, state, district, season in cases:
        # Resolve exact key in ingested APY JSON (handles legacy spellings if any)
        raw_doc = json.loads((YIELD_DIR / f"{crop_id}.json").read_text(encoding="utf-8"))
        dmap = raw_doc["records_by_state"][state]
        dist_key = next(k for k in dmap if district in k.upper())
        y_pts = _load_real_district_series(crop_id, state, dist_key, season)

        block = compute_income_history(
            crop_id=crop_id,
            state=state,
            season=season,
            yield_series=y_pts,
            yield_scope="district",
        )
        assert block.status == "ok", f"{crop_id}/{district}: {block.reason}"
        assert block.seasons_used == 10
        assert block.band_available is True
        assert block.costs_included is False
        assert block.cost_note == "costs_not_included"
        assert block.net_band_per_acre is None
        assert block.latest_reference_msp_year == "2026-27"
        assert block.latest_reference_msp_price is not None

        # Hand-calculate independently from raw JSON + official MSP + WPI
        hist_prices = {r["year"]: float(r["price"]) for r in msp_doc["crops"][crop_id]["historical_series"]}
        overlaps = sorted(
            [p for p in y_pts if f"{p.year}-{str((p.year + 1) % 100).zfill(2)}" in hist_prices],
            key=lambda p: p.year,
        )[-10:]
        base_lbl = f"{overlaps[-1].year}-{str((overlaps[-1].year + 1) % 100).zfill(2)}"
        base_wpi = float(wpi[base_lbl])

        exp_real_ac = []
        exp_real_ha = []
        for idx, yp in enumerate(overlaps):
            lbl = f"{yp.year}-{str((yp.year + 1) % 100).zfill(2)}"
            nom_ha = (yp.yield_kg_ha / 100.0) * hist_prices[lbl]
            nom_ac = nom_ha * ACRE_TO_HA
            assert block.series[idx].nominal_gross_inr_per_ha == round(nom_ha)
            assert block.series[idx].nominal_gross_inr_per_acre == round(nom_ac)
            f = base_wpi / float(wpi[lbl])
            exp_real_ha.append(nom_ha * f)
            exp_real_ac.append(nom_ac * f)

        assert block.base_year_label == base_lbl
        assert block.gross_band_per_acre is not None
        assert block.gross_band_per_acre.median_inr == round_nearest_100(statistics.median(exp_real_ac))
        assert block.gross_band_per_acre.min_inr == round_nearest_100(min(exp_real_ac))
        assert block.gross_band_per_acre.max_inr == round_nearest_100(max(exp_real_ac))
        assert block.gross_band_per_ha is not None
        assert block.gross_band_per_ha.median_inr == round_nearest_100(statistics.median(exp_real_ha))


def test_rice_and_cotton_stay_unavailable_due_to_basis_mismatch() -> None:
    sample_y = [
        YieldYearPoint(year=y, yield_kg_ha=2500.0, area_ha=1000.0, production_tonnes=2500.0)
        for y in range(2005, 2015)
    ]
    rice = compute_income_history(
        crop_id="rice",
        state="KARNATAKA",
        season="kharif",
        yield_series=sample_y,
        yield_scope="district",
    )
    assert rice.status == "unavailable"
    assert rice.reason == "price_basis_mismatch_rice_vs_paddy"
    assert rice.gross_band_per_acre is None
    assert rice.latest_reference_msp_price is not None

    cotton = compute_income_history(
        crop_id="cotton",
        state="KARNATAKA",
        season="kharif",
        yield_series=sample_y,
        yield_scope="district",
    )
    assert cotton.status == "unavailable"
    assert cotton.reason == "price_basis_mismatch_lint_vs_kapas"
    assert cotton.gross_band_per_acre is None
    assert cotton.latest_reference_msp_price is not None


def test_missing_data_and_fewer_than_eight_seasons_no_band() -> None:
    # Empty district yield -> honest empty
    empty_b = compute_income_history(
        crop_id="ragi",
        state="KARNATAKA",
        season="kharif",
        yield_series=[],
        yield_scope="none",
    )
    assert empty_b.status == "empty"
    assert empty_b.reason == "missing_yield_history"

    # Unknown crop -> missing price series
    no_price = compute_income_history(
        crop_id="cardamom",
        state="KARNATAKA",
        season="kharif",
        yield_series=[YieldYearPoint(year=2014, yield_kg_ha=1000.0, area_ha=100.0, production_tonnes=100.0)],
        yield_scope="district",
    )
    assert no_price.status == "unavailable"
    assert no_price.reason == "missing_price_series"

    # 6 overlapping seasons (< 8) -> yearly series only, NO band drawn
    short_y = [
        YieldYearPoint(year=y, yield_kg_ha=1500.0, area_ha=100.0, production_tonnes=150.0)
        for y in range(2009, 2015)
    ]
    short_b = compute_income_history(
        crop_id="maize",
        state="KARNATAKA",
        season="kharif",
        yield_series=short_y,
        yield_scope="district",
    )
    assert short_b.status == "ok"
    assert short_b.seasons_used == 6
    assert short_b.band_available is False
    assert short_b.gross_band_per_acre is None
    assert len(short_b.series) == 6

    # Missing deflator -> yearly nominal series only, NO band drawn
    full_y = [
        YieldYearPoint(year=y, yield_kg_ha=1500.0, area_ha=100.0, production_tonnes=150.0)
        for y in range(2005, 2015)
    ]
    no_wpi = compute_income_history(
        crop_id="maize",
        state="KARNATAKA",
        season="kharif",
        yield_series=full_y,
        yield_scope="district",
        wpi_doc={"values": {}},
    )
    assert no_wpi.status == "ok"
    assert no_wpi.band_available is False
    assert no_wpi.reason == "deflator_incomplete"
    assert no_wpi.gross_band_per_acre is None
