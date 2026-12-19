"""Historical gross value ("what past seasons paid") computation using official yield & price series.

Key accuracy & honesty guarantees:
- Exact unit conversions: 1 ha = 2.47105381 acres (1 acre = 0.40468564224 ha), 1 q = 100 kg.
- Strict product-basis matching: `rice` (milled vs paddy MSP) and `cotton` (lint vs kapas MSP)
  return `status="unavailable"` with explicit reasons; zero memory-derived conversion factors.
- Last N=10 overlapping seasons; range band computed strictly in constant rupees of the latest
  overlap season (deflated via RBI/OEA WPI All Commodities, base 2004-05=100, TODO-VERIFY) ONLY
  when n >= 8 and the index covers all seasons in the band; otherwise yearly series only.
- Displayed band rupees rounded to nearest Rs 100; full unrounded integer values kept for tables.
- Today's reference MSP is returned separately and NEVER multiplied by older yields.
- Costs omitted honestly (`costs_included=False`, `cost_note="costs_not_included"`) until verified
  state-level DES/CACP A2+FL or C2 tables are ingested into `cost_of_cultivation.json`.
"""

from __future__ import annotations

import json
import statistics
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import DATA_DIR
from app.schemas import IncomeBand, IncomeHistoryBlock, IncomeHistoryYearPoint, YieldYearPoint

MSP_HISTORY_PATH = DATA_DIR / "msp_history.json"
WPI_PATH = DATA_DIR / "wpi_india.json"
COSTS_PATH = DATA_DIR / "cost_of_cultivation.json"

KG_PER_QUINTAL = 100.0
HA_TO_ACRE = 2.47105381
ACRE_TO_HA = 1.0 / HA_TO_ACRE  # 0.40468564224...
DEFAULT_WINDOW_N = 10
MIN_SEASONS_FOR_BAND = 8


def round_nearest_100(value: float) -> int:
    """Round rupee values to the nearest Rs 100 for display."""
    return int(round(value / 100.0) * 100)


def map_yield_year_to_msp_label(yield_year: int, season: str) -> tuple[str, str]:
    """Map DES APY integer `year` to official GoI agricultural/MSP year label `YYYY-YY`.

    Per GoI CACP/DES conventions:
    - Kharif `year = Y` (sown Jun-Jul Y, harvested Sep-Nov Y) -> KMS `Y-(Y+1)`.
    - Whole-year / Sugarcane `year = Y` -> sugar/crop season `Y-(Y+1)` (Oct Y - Sep Y+1).
    - Rabi `year = Y` (sown Oct-Dec Y, harvested Mar-May Y+1) -> DES APY crop-year label `Y-(Y+1)`
      (note: coarse cereal MSPs are announced with the `Y-(Y+1)` crop year, while rabi market
      procurement peaks in Mar-May `Y+1`).
    - Zaid `year = Y` -> mapped to `Y-(Y+1)` crop year.
    """
    label = f"{yield_year}-{str((yield_year + 1) % 100).zfill(2)}"
    se = season.strip().lower()
    if se == "rabi":
        note = (
            f"APY crop year {label} (sown Oct-Dec {yield_year}, harvested Mar-May {yield_year + 1}) "
            f"paired with GoI crop-year {label} MSP; rabi market arrivals peak in {yield_year + 1}."
        )
    elif se in {"whole_year", "sugarcane"}:
        note = f"APY year {label} paired with GoI sugar/crop season {label} (Oct-Sep)."
    else:
        note = f"APY {se} year {label} paired with GoI {label} Kharif Marketing Season MSP."
    return label, note


@lru_cache(maxsize=1)
def _load_msp_history(path: Path = MSP_HISTORY_PATH) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_wpi(path: Path = WPI_PATH) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_costs(path: Path = COSTS_PATH) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _make_band(values: list[float]) -> IncomeBand:
    v_min = min(values)
    v_med = float(statistics.median(values))
    v_max = max(values)
    return IncomeBand(
        min_inr=round_nearest_100(v_min),
        median_inr=round_nearest_100(v_med),
        max_inr=round_nearest_100(v_max),
        raw_min_inr=int(round(v_min)),
        raw_median_inr=int(round(v_med)),
        raw_max_inr=int(round(v_max)),
    )


def compute_income_history(
    *,
    crop_id: str,
    state: str,
    season: str,
    yield_series: list[YieldYearPoint],
    yield_scope: str,
    window_size: int = DEFAULT_WINDOW_N,
    msp_doc: dict[str, Any] | None = None,
    wpi_doc: dict[str, Any] | None = None,
    costs_doc: dict[str, Any] | None = None,
) -> IncomeHistoryBlock:
    """Compute historical gross (and optional net if verified costs exist) value band."""
    cid = crop_id.strip().lower()
    msp_root = msp_doc if msp_doc is not None else _load_msp_history()
    wpi_root = wpi_doc if wpi_doc is not None else _load_wpi()
    costs_root = costs_doc if costs_doc is not None else _load_costs()

    crop_entry = (msp_root.get("crops") or {}).get(cid)
    if not crop_entry:
        return IncomeHistoryBlock(
            status="unavailable",
            reason="missing_price_series",
            detail="No official historical price series available for this crop.",
            scope="none",
            window_size=window_size,
        )

    # Reference today's MSP separately (NEVER multiplied by historical yields)
    ref_series = crop_entry.get("series") or []
    latest_ref = ref_series[-1] if ref_series else None
    ref_year = str(latest_ref.get("year") or "") if latest_ref else ""
    ref_price = float(latest_ref["price"]) if latest_ref and latest_ref.get("price") is not None else None
    ref_type = str(crop_entry.get("price_type") or "")

    basis_status = str(crop_entry.get("price_basis_status") or "matched")
    basis_note = str(crop_entry.get("price_basis_note") or "")
    source_url = str(crop_entry.get("source_url") or msp_root.get("source_url") or "")
    verification = str(crop_entry.get("verification") or msp_root.get("verification") or "TODO-VERIFY")

    # Enforce strict Rice / Cotton product-basis guard (never silently multiply mismatched bases)
    if basis_status != "matched":
        reason_code = str(crop_entry.get("price_basis_reason") or "price_basis_mismatch")
        return IncomeHistoryBlock(
            status="unavailable",
            reason=reason_code,
            detail=basis_note or "Official price basis does not match official yield product basis.",
            scope="none",
            price_series_used="none",
            price_type=ref_type,
            price_basis_note=basis_note,
            window_size=window_size,
            latest_reference_msp_year=ref_year,
            latest_reference_msp_price=ref_price,
            latest_reference_msp_type=ref_type,
            verification=verification,
            source_url=source_url,
        )

    if not yield_series:
        return IncomeHistoryBlock(
            status="empty",
            reason="missing_yield_history",
            detail="History not yet available for your district.",
            scope="none",
            price_series_used="msp_history",
            price_type=ref_type,
            price_basis_note=basis_note,
            window_size=window_size,
            latest_reference_msp_year=ref_year,
            latest_reference_msp_price=ref_price,
            latest_reference_msp_type=ref_type,
            verification=verification,
            source_url=source_url,
        )

    hist_rows = crop_entry.get("historical_series") or []
    price_by_label: dict[str, tuple[float, str]] = {}
    for row in hist_rows:
        yr_lbl = str(row.get("year") or "").strip()
        if yr_lbl and row.get("price") is not None:
            price_by_label[yr_lbl] = (
                float(row["price"]),
                str(row.get("price_type") or ref_type or "MSP"),
            )

    wpi_values: dict[str, float] = {
        str(k): float(v) for k, v in (wpi_root.get("values") or {}).items() if v is not None
    }
    deflator_name = str(wpi_root.get("index_name") or "")
    deflator_url = str(wpi_root.get("source_url") or "")

    # Optional verified state-level cost records (currently empty -> gross only)
    st_costs = (costs_root.get("records") or {}).get(state.strip().upper(), {}).get(cid, {})

    # Match overlapping yield years & official MSP/SMP/FRP labels strictly
    matched_raw: list[tuple[YieldYearPoint, str, float, str, str]] = []
    for yp in sorted(yield_series, key=lambda p: p.year):
        if yp.yield_kg_ha <= 0:
            continue
        lbl, align_note = map_yield_year_to_msp_label(yp.year, season)
        if lbl in price_by_label:
            pr, ptype = price_by_label[lbl]
            matched_raw.append((yp, lbl, pr, ptype, align_note))

    if not matched_raw:
        return IncomeHistoryBlock(
            status="empty",
            reason="no_overlapping_yield_price_years",
            detail="No overlapping official yield and price years exist for this crop.",
            scope=yield_scope if yield_scope in {"district", "state"} else "none",  # type: ignore[arg-type]
            price_series_used="msp_history",
            price_type=ref_type,
            price_basis_note=basis_note,
            window_size=window_size,
            latest_reference_msp_year=ref_year,
            latest_reference_msp_price=ref_price,
            latest_reference_msp_type=ref_type,
            verification=verification,
            source_url=source_url,
        )

    # Trim to last N overlapping seasons
    windowed = matched_raw[-window_size:] if window_size > 0 else matched_raw
    latest_yp, base_year_label, _, latest_ptype, align_note = windowed[-1]
    base_wpi = wpi_values.get(base_year_label)

    points: list[IncomeHistoryYearPoint] = []
    real_ha_vals: list[float] = []
    real_ac_vals: list[float] = []
    costs_all_present = True
    cost_concept_used = ""
    cost_latest_year: int | None = None

    for yp, lbl, pr, ptype, _ in windowed:
        nom_ha = (yp.yield_kg_ha / KG_PER_QUINTAL) * pr
        nom_ac = nom_ha * ACRE_TO_HA
        yr_wpi = wpi_values.get(lbl)
        real_ha: float | None = None
        real_ac: float | None = None
        if base_wpi is not None and yr_wpi is not None and yr_wpi > 0:
            factor = base_wpi / yr_wpi
            real_ha = nom_ha * factor
            real_ac = nom_ac * factor
            real_ha_vals.append(real_ha)
            real_ac_vals.append(real_ac)

        c_rec = st_costs.get(str(yp.year)) or st_costs.get(lbl)
        cost_ha: int | None = None
        cost_ac: int | None = None
        net_ha: int | None = None
        net_ac: int | None = None
        if c_rec and c_rec.get("cost_inr_per_ha") is not None:
            c_val_ha = float(c_rec["cost_inr_per_ha"])
            cost_ha = int(round(c_val_ha))
            cost_ac = int(round(c_val_ha * ACRE_TO_HA))
            net_ha = int(round(nom_ha - c_val_ha))
            net_ac = int(round(nom_ac - c_val_ha * ACRE_TO_HA))
            cost_concept_used = str(c_rec.get("cost_concept") or "")
            cost_latest_year = yp.year
        else:
            costs_all_present = False

        points.append(
            IncomeHistoryYearPoint(
                year=yp.year,
                season_label=lbl,
                yield_kg_ha=round(yp.yield_kg_ha, 1),
                price_inr_per_q=round(pr, 2),
                price_type=ptype,
                nominal_gross_inr_per_ha=int(round(nom_ha)),
                nominal_gross_inr_per_acre=int(round(nom_ac)),
                wpi_index=round(yr_wpi, 1) if yr_wpi is not None else None,
                real_gross_inr_per_ha=int(round(real_ha)) if real_ha is not None else None,
                real_gross_inr_per_acre=int(round(real_ac)) if real_ac is not None else None,
                cost_inr_per_ha=cost_ha,
                cost_inr_per_acre=cost_ac,
                net_inr_per_ha=net_ha,
                net_inr_per_acre=net_ac,
            )
        )

    n_used = len(points)
    all_deflated = len(real_ha_vals) == n_used and base_wpi is not None
    # Draw band ONLY when n >= 8 AND all seasons in the band have cited real-terms deflation
    band_available = bool(n_used >= MIN_SEASONS_FOR_BAND and all_deflated)

    gross_band_ha = _make_band(real_ha_vals) if band_available else None
    gross_band_ac = _make_band(real_ac_vals) if band_available else None

    net_band_ha: IncomeBand | None = None
    net_band_ac: IncomeBand | None = None
    if band_available and costs_all_present and points:
        net_real_ha: list[float] = []
        net_real_ac: list[float] = []
        for pt in points:
            if (
                pt.wpi_index
                and base_wpi
                and pt.net_inr_per_ha is not None
                and pt.net_inr_per_acre is not None
            ):
                f = base_wpi / pt.wpi_index
                net_real_ha.append(pt.net_inr_per_ha * f)
                net_real_ac.append(pt.net_inr_per_acre * f)
        if len(net_real_ha) == n_used:
            net_band_ha = _make_band(net_real_ha)
            net_band_ac = _make_band(net_real_ac)

    return IncomeHistoryBlock(
        status="ok",
        reason=""
        if band_available
        else ("insufficient_seasons_for_band" if n_used < MIN_SEASONS_FOR_BAND else "deflator_incomplete"),
        detail="",
        scope=yield_scope if yield_scope in {"district", "state"} else "none",  # type: ignore[arg-type]
        price_series_used="msp_history",
        price_type=latest_ptype,
        price_basis_note=basis_note,
        season_alignment_note=align_note,
        year_range=f"{points[0].season_label}..{points[-1].season_label}",
        latest_year=latest_yp.year,
        latest_official_yield_year_label=base_year_label,
        base_year_label=base_year_label if band_available else "",
        deflator_name=deflator_name,
        deflator_url=deflator_url,
        seasons_used=n_used,
        window_size=window_size,
        band_available=band_available,
        gross_band_per_acre=gross_band_ac,
        gross_band_per_ha=gross_band_ha,
        costs_included=bool(costs_all_present and points),
        cost_concept=cost_concept_used,
        cost_year=cost_latest_year,
        cost_note="" if (costs_all_present and points) else "costs_not_included",
        net_band_per_acre=net_band_ac,
        net_band_per_ha=net_band_ha,
        latest_reference_msp_year=ref_year,
        latest_reference_msp_price=ref_price,
        latest_reference_msp_type=ref_type,
        series=points,
        verification=verification,
        source_url=source_url,
    )
