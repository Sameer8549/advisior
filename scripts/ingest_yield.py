"""Ingest official district-wise, season-wise crop Area-Production-Yield (APY) data.

Supports:
1. Live paginated fetch from data.gov.in resource 35be999b-0208-4354-b557-f6ca9a5355de
   (Ministry of Agriculture & Farmers Welfare / DES, published under GODL-India).
2. Local CSV ingestion (--input <path>) for manually downloaded DES APY, data.gov.in,
   or ICRISAT District Level Database (DLD) CSV files when offline or API-blocked.

Filters strictly to the 8 supported crops (tur, jowar, cotton, rice, maize, ragi,
groundnut, sugarcane), normalizes district names/splits, converts Cotton(lint)
170 kg bales accurately to tonnes & kg/ha, and writes compact versioned JSON files
under backend/app/data/yield/.
"""

from __future__ import annotations

import argparse
import csv
import json
import ssl
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
YIELD_DIR = BACKEND_DIR / "app" / "data" / "yield"
ALIASES_PATH = YIELD_DIR / "district_aliases.json"

sys.path.insert(0, str(BACKEND_DIR))
from app.config import get_settings

DATAGOV_APY_RESOURCE_ID = "35be999b-0208-4354-b557-f6ca9a5355de"
DATAGOV_APY_URL = f"https://api.data.gov.in/resource/{DATAGOV_APY_RESOURCE_ID}"

CROP_QUERY_MAP: dict[str, list[str]] = {
    "tur": ["Arhar/Tur"],
    "jowar": ["Jowar"],
    "cotton": ["Cotton(lint)"],
    "rice": ["Rice"],
    "maize": ["Maize"],
    "ragi": ["Ragi"],
    "groundnut": ["Groundnut"],
    "sugarcane": ["Sugarcane"],
}

CROP_NAME_ALIASES: dict[str, str] = {
    "arhar/tur": "tur",
    "arhar": "tur",
    "tur": "tur",
    "pigeonpea": "tur",
    "pigeon pea": "tur",
    "redgram": "tur",
    "jowar": "jowar",
    "sorghum": "jowar",
    "cotton(lint)": "cotton",
    "cotton (lint)": "cotton",
    "cotton": "cotton",
    "rice": "rice",
    "paddy": "rice",
    "maize": "maize",
    "ragi": "ragi",
    "finger millet": "ragi",
    "groundnut": "groundnut",
    "sugarcane": "sugarcane",
}

STATE_ALIASES: dict[str, str] = {
    "orissa": "ODISHA",
    "uttaranchal": "UTTARAKHAND",
    "pondicherry": "PUDUCHERRY",
    "jammu and kashmir ": "JAMMU AND KASHMIR",
    "andaman and nicobar islands": "ANDAMAN AND NICOBAR ISLANDS",
    "the dadra and nagar haveli and daman and diu": "DADRA AND NAGAR HAVELI",
}

SEASON_MAP: dict[str, str] = {
    "kharif": "kharif",
    "rabi": "rabi",
    "summer": "zaid",
    "zaid": "zaid",
    "whole year": "whole_year",
    "annual": "whole_year",
    "autumn": "kharif",
    "winter": "rabi",
}


def load_district_aliases() -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    if not ALIASES_PATH.is_file():
        return {}, {}
    data = json.loads(ALIASES_PATH.read_text(encoding="utf-8"))
    renames = {
        k.strip().lower(): v.strip().upper() for k, v in data.get("renames", {}).items()
    }
    splits = {k.strip().upper(): v for k, v in data.get("parent_splits", {}).items()}
    return renames, splits


def normalize_state(raw: str) -> str:
    cleaned = " ".join(str(raw or "").strip().split())
    low = cleaned.lower()
    return STATE_ALIASES.get(low, cleaned.upper())


def normalize_district(raw: str, renames: dict[str, str]) -> str:
    cleaned = " ".join(str(raw or "").strip().split())
    low = cleaned.lower()
    return renames.get(low, cleaned.upper())


def normalize_season(raw: str) -> str | None:
    cleaned = " ".join(str(raw or "").strip().split()).lower()
    return SEASON_MAP.get(cleaned)


def _to_float(val: Any) -> float | None:
    if (
        val is None
        or val == ""
        or str(val).strip().upper() in {"NA", "N/A", "-", "NULL"}
    ):
        return None
    try:
        return float(str(val).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _to_year(val: Any) -> int | None:
    if val is None:
        return None
    s = str(val).strip()
    if len(s) >= 4 and s[:4].isdigit():
        yr = int(s[:4])
        if 1950 <= yr <= 2035:
            return yr
    return None


def _agmarknet_ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def fetch_datagovin_records(api_key: str) -> list[dict[str, Any]]:
    """Fetch all records for the 8 supported crops from data.gov.in APY API."""
    if not api_key.strip():
        raise RuntimeError(
            "DATA_GOV_IN_API_KEY is not configured in backend/.env. "
            "See docs/DATA_SOURCES.md for manual download + --input CSV steps."
        )
    all_rows: list[dict[str, Any]] = []
    ctx = _agmarknet_ssl_context()
    with httpx.Client(
        verify=ctx,
        headers={
            "User-Agent": "Advisior/0.1 (yield-ingest)",
            "Accept": "application/json",
        },
        timeout=30.0,
    ) as client:
        for crop_id, query_names in CROP_QUERY_MAP.items():
            for crop_query in query_names:
                offset = 0
                limit = 1000
                total_expected: int | None = None
                while True:
                    resp = None
                    for attempt in range(4):
                        try:
                            r = client.get(
                                DATAGOV_APY_URL,
                                params={
                                    "api-key": api_key,
                                    "format": "json",
                                    "limit": limit,
                                    "offset": offset,
                                    "filters[crop]": crop_query,
                                },
                            )
                            if r.status_code == 200:
                                resp = r.json()
                                break
                            if r.status_code in {429, 500, 502, 503, 504}:
                                time.sleep(1.5 * (attempt + 1))
                                continue
                            raise RuntimeError(
                                f"data.gov.in HTTP {r.status_code}: {r.text[:200]}"
                            )
                        except httpx.HTTPError as exc:
                            if attempt == 3:
                                raise RuntimeError(
                                    f"Network error fetching {crop_query}: {exc}"
                                ) from exc
                            time.sleep(1.5 * (attempt + 1))
                    if not isinstance(resp, dict):
                        msg = f"Unexpected empty/non-dict response for {crop_query}"
                        raise TypeError(msg)
                    batch = resp.get("records") or []
                    if total_expected is None:
                        total_expected = int(resp.get("total") or 0)
                        print(
                            f"[{crop_id}] Fetching {crop_query}: total={total_expected} records...",
                            flush=True,
                        )
                    if not batch:
                        break
                    for rec in batch:
                        rec["_resolved_crop_id"] = crop_id
                        all_rows.append(rec)
                    offset += len(batch)
                    if offset >= total_expected or len(batch) < limit:
                        break
    return all_rows


def load_csv_records(csv_path: Path) -> list[dict[str, Any]]:
    """Load district-wise APY records from a manually downloaded data.gov.in / DES / ICRISAT CSV."""
    rows: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            norm = {k.strip().lower().replace(" ", "_"): v for k, v in row.items() if k}
            raw_crop = (
                norm.get("crop") or norm.get("crop_name") or norm.get("commodity") or ""
            ).strip()
            crop_id = CROP_NAME_ALIASES.get(raw_crop.lower())
            if not crop_id:
                continue
            state = norm.get("state_name") or norm.get("state") or ""
            district = (
                norm.get("district_name")
                or norm.get("dist_name")
                or norm.get("district")
                or ""
            )
            year = norm.get("crop_year") or norm.get("year")
            season = norm.get("season") or "Whole Year"
            area = norm.get("area_") or norm.get("area") or norm.get("area_ha")
            prod = (
                norm.get("production_")
                or norm.get("production")
                or norm.get("production_tonnes")
            )
            rows.append(
                {
                    "_resolved_crop_id": crop_id,
                    "state_name": state,
                    "district_name": district,
                    "crop_year": year,
                    "season": season,
                    "crop": raw_crop,
                    "area_": area,
                    "production_": prod,
                }
            )
    return rows


def build_and_write_datasets(
    raw_rows: list[dict[str, Any]],
    *,
    source_name: str,
    source_url: str,
    licence: str,
) -> dict[str, Any]:
    """Aggregate, normalize, and write per-crop JSON files + manifest.json."""
    YIELD_DIR.mkdir(parents=True, exist_ok=True)
    renames, _splits = load_district_aliases()
    now_iso = datetime.now(UTC).isoformat(timespec="seconds")

    # crop -> state -> district -> season -> year -> [area_ha, production_tonnes]
    dist_agg: dict[str, dict[str, dict[str, dict[str, dict[int, list[float]]]]]] = (
        defaultdict(
            lambda: defaultdict(
                lambda: defaultdict(
                    lambda: defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
                )
            )
        )
    )
    state_agg: dict[str, dict[str, dict[str, dict[int, list[float]]]]] = defaultdict(
        lambda: defaultdict(
            lambda: defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
        )
    )

    skipped = 0
    for rec in raw_rows:
        crop_id = rec.get("_resolved_crop_id") or CROP_NAME_ALIASES.get(
            str(rec.get("crop") or "").strip().lower()
        )
        if crop_id not in CROP_QUERY_MAP:
            skipped += 1
            continue
        state = normalize_state(str(rec.get("state_name") or ""))
        district = normalize_district(str(rec.get("district_name") or ""), renames)
        year = _to_year(rec.get("crop_year"))
        season = normalize_season(str(rec.get("season") or ""))
        area = _to_float(rec.get("area_"))
        prod_raw = _to_float(rec.get("production_"))

        if (
            not state
            or not district
            or year is None
            or season is None
            or area is None
            or area <= 0
            or prod_raw is None
            or prod_raw < 0
        ):
            skipped += 1
            continue

        # In official Indian APY (DES / data.gov.in 35be999b), Cotton(lint) production is in bales of 170 kg.
        raw_crop_label = str(rec.get("crop") or "").lower()
        if crop_id == "cotton" and (
            "lint" in raw_crop_label
            or "bale" in source_name.lower()
            or "data.gov.in" in source_name.lower()
        ):
            prod_tonnes = prod_raw * 0.17
        else:
            prod_tonnes = prod_raw

        d_cell = dist_agg[crop_id][state][district][season][year]
        d_cell[0] += area
        d_cell[1] += prod_tonnes

        s_cell = state_agg[crop_id][state][season][year]
        s_cell[0] += area
        s_cell[1] += prod_tonnes

    manifest_crops: dict[str, Any] = {}
    for crop_id in sorted(CROP_QUERY_MAP):
        records_by_state: dict[str, Any] = {}
        state_totals: dict[str, Any] = {}
        years_seen: set[int] = set()
        district_pairs: set[tuple[str, str]] = set()
        karnataka_districts: set[str] = set()

        for state in sorted(dist_agg[crop_id]):
            records_by_state[state] = {}
            for district in sorted(dist_agg[crop_id][state]):
                district_pairs.add((state, district))
                if state == "KARNATAKA":
                    karnataka_districts.add(district)
                records_by_state[state][district] = {}
                for season in sorted(dist_agg[crop_id][state][district]):
                    series = []
                    for yr in sorted(dist_agg[crop_id][state][district][season]):
                        area_sum, prod_sum = dist_agg[crop_id][state][district][season][
                            yr
                        ]
                        if area_sum <= 0:
                            continue
                        years_seen.add(yr)
                        series.append(
                            {
                                "year": yr,
                                "area_ha": round(area_sum, 1),
                                "production_tonnes": round(prod_sum, 1),
                                "yield_kg_ha": round((prod_sum * 1000.0) / area_sum, 1),
                            }
                        )
                    if series:
                        records_by_state[state][district][season] = series

        for state in sorted(state_agg[crop_id]):
            state_totals[state] = {}
            for season in sorted(state_agg[crop_id][state]):
                s_series = []
                for yr in sorted(state_agg[crop_id][state][season]):
                    area_sum, prod_sum = state_agg[crop_id][state][season][yr]
                    if area_sum <= 0:
                        continue
                    s_series.append(
                        {
                            "year": yr,
                            "area_ha": round(area_sum, 1),
                            "production_tonnes": round(prod_sum, 1),
                            "yield_kg_ha": round((prod_sum * 1000.0) / area_sum, 1),
                        }
                    )
                if s_series:
                    state_totals[state][season] = s_series

        payload = {
            "schema_version": "1.0",
            "crop_id": crop_id,
            "source_name": source_name,
            "source_url": source_url,
            "licence": licence,
            "cotton_unit_note": "Cotton(lint) production converted at 1 bale = 170 kg (0.17 tonnes) per DES/UPAg official convention."
            if crop_id == "cotton"
            else "",
            "retrieved_at": now_iso,
            "records_by_state": records_by_state,
            "state_totals": state_totals,
        }
        out_path = YIELD_DIR / f"{crop_id}.json"
        out_path.write_text(
            json.dumps(payload, separators=(",", ":"), ensure_ascii=False),
            encoding="utf-8",
        )

        manifest_crops[crop_id] = {
            "states_count": len(records_by_state),
            "districts_count": len(district_pairs),
            "karnataka_districts_count": len(karnataka_districts),
            "min_year": min(years_seen) if years_seen else None,
            "max_year": max(years_seen) if years_seen else None,
            "file": out_path.name,
            "bytes": out_path.stat().st_size,
        }

    manifest = {
        "schema_version": "1.0",
        "source_name": source_name,
        "source_url": source_url,
        "licence": licence,
        "retrieved_at": now_iso,
        "skipped_rows": skipped,
        "crops": manifest_crops,
    }
    (YIELD_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ingest official APY district yield statistics for Advisior's 8 crops."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Optional path to local APY CSV file instead of live data.gov.in API",
    )
    args = parser.parse_args()

    if args.input is not None:
        if not args.input.is_file():
            print(f"ERROR: CSV file not found: {args.input}", file=sys.stderr)
            return 1
        raw_rows = load_csv_records(args.input)
        manifest = build_and_write_datasets(
            raw_rows,
            source_name=f"Local official APY CSV ({args.input.name})",
            source_url="https://data.gov.in/catalog/district-wise-season-wise-crop-production-statistics",
            licence="GODL-India",
        )
    else:
        settings = get_settings()
        raw_rows = fetch_datagovin_records(settings.DATA_GOV_IN_API_KEY)
        manifest = build_and_write_datasets(
            raw_rows,
            source_name="Ministry of Agriculture & Farmers Welfare / DES via data.gov.in (District-wise, season-wise crop production statistics)",
            source_url=f"https://api.data.gov.in/resource/{DATAGOV_APY_RESOURCE_ID}",
            licence="GODL-India",
        )

    print("Ingestion complete:", json.dumps(manifest["crops"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
