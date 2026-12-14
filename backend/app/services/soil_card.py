"""In-memory Soil Health Card Vision parser with strict validation and card-only advice."""

from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any

from app.providers.base import ProviderError
from app.providers.registry import ProviderRegistry
from app.schemas import LangCode, SoilCardParseResponse, SoilCardUncertainField, SoilType
from app.services.voice import LANG_TO_BCP47

MAX_SOIL_CARD_BYTES = 10 * 1024 * 1024  # Strictly reject >= 10 MB uploads
SOIL_CARD_TIMEOUT_SECONDS = 20.0

FIELD_BOUNDS: dict[str, tuple[float, float]] = {
    "ph": (3.0, 10.0),
    "n": (0.0, 2000.0),
    "p": (0.0, 500.0),
    "k": (0.0, 2000.0),
    "ec": (0.0, 30.0),
    "organic_carbon": (0.0, 10.0),
}
CORE_ML_FIELDS = ("n", "p", "k", "ph")

# Multilingual labels matched cleanly across en, kn, hi, te, ta
_PARAM_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    "ph": (
        re.compile(r"\bsoil\s*ph\b|\bp\.?\s*h\.?\b", re.I),
        re.compile(r"ರಸಸಾರ|ಪಿ\.?\s*ಎಚ್"),
        re.compile(r"पी\.?\s*एच"),
        re.compile(r"పి\.?\s*హెచ్"),
        re.compile(r"அமில\s*கார|பி\.?\s*ஹெச்"),
    ),
    "ec": (
        re.compile(r"\be\.?\s*c\.?\b|electrical\s+conductivity", re.I),
        re.compile(r"ವಿದ್ಯುತ್\s*ವಾಹಕತೆ|ಇ\.?\s*ಸಿ"),
        re.compile(r"विद्युत\s*चालकता|ई\.?\s*सी"),
        re.compile(r"విద్యుత్\s*వాహకత|ఇ\.?\s*సి"),
        re.compile(r"மின்கடத்து|இ\.?\s*சி"),
    ),
    "organic_carbon": (
        re.compile(r"organic\s*carbon|\(\s*oc\s*\)|\boc\b", re.I),
        re.compile(r"ಸಾವಯವ\s*ಇಂಗಾಲ"),
        re.compile(r"जैविक\s*कार्बन|ऑर्गेनिक\s*कार्बन"),
        re.compile(r"సేంద్రియ\s*కర్బనం"),
        re.compile(r"அங்கக\s*கரிமம்"),
    ),
    "n": (
        re.compile(r"available\s+nitrogen|nitrogen\s*\(\s*n\s*\)|\bnitrogen\b", re.I),
        re.compile(r"ಸಾರಜನಕ"),
        re.compile(r"नाइट्रोजन|नत्रजन"),
        re.compile(r"నత్రజని|నత్రజనం"),
        re.compile(r"தழைச்சத்து|நைட்ரஜன்"),
    ),
    "p": (
        re.compile(
            r"available\s+phosphor(?:us|ous)|phosphor(?:us|ous)\s*\(\s*p\s*\)|\bphosphor(?:us|ous)\b", re.I
        ),
        re.compile(r"ರಂಜಕ"),
        re.compile(r"फास्फोरस|फॉस्फोरस|स्फुरद"),
        re.compile(r"భాస్వరం"),
        re.compile(r"மணிச்சத்து|பாஸ்பரஸ்"),
    ),
    "k": (
        re.compile(r"available\s+potassium|potassium\s*\(\s*k\s*\)|\bpotassium\b|\bpotash\b", re.I),
        re.compile(r"ಪೊಟ್ಯಾಶ್|ಪೊಟ್ಯಾಸಿಯಮ್"),
        re.compile(r"पोटाश|पोटेशियम"),
        re.compile(r"పొటాషియం|పొటాష్"),
        re.compile(r"சாம்பல்\s*சத்து|பொட்டாசியம்"),
    ),
}

_SOIL_TYPE_PATTERNS: dict[SoilType, tuple[re.Pattern[str], ...]] = {
    SoilType.BLACK: (
        re.compile(r"\bblack(?:\s*soil|\s*regur|\s*cotton)?\b|\bregur\b", re.I),
        re.compile(r"ಕಪ್ಪು\s*ಮಣ್ಣು|ರೆಗೂರ್"),
        re.compile(r"काली\s*मिट्टी|रेगुर"),
        re.compile(r"నల్లరేగడి|నల్ల\s*మట్టి"),
        re.compile(r"கரிசல்\s*மண்"),
    ),
    SoilType.RED: (
        re.compile(r"\bred(?:\s*soil|\s*loam)?\b", re.I),
        re.compile(r"ಕೆಂಪು\s*ಮಣ್ಣು"),
        re.compile(r"लाल\s*मिट्टी"),
        re.compile(r"ఎర్ర\s*నేల|ఎర్ర\s*మట్టి"),
        re.compile(r"செம்மண்"),
    ),
    SoilType.ALLUVIAL: (
        re.compile(r"\balluvial(?:\s*soil)?\b", re.I),
        re.compile(r"ಮೆಕ್ಕಲು\s*ಮಣ್ಣು"),
        re.compile(r"जलोढ़\s*मिट्टी|कांप\s*मिट्टी"),
        re.compile(r"ఒండ్రు\s*నేల|ఒండ్రు\s*మట్టి"),
        re.compile(r"வண்டல்\s*மண்"),
    ),
    SoilType.SANDY: (
        re.compile(r"\bsandy(?:\s*soil|\s*loam)?\b", re.I),
        re.compile(r"ಮರಳು\s*ಮಣ್ಣು"),
        re.compile(r"बलुई\s*मिट्टी|रेतीली\s*मिट्टी"),
        re.compile(r"ఇసుక\s*నేల|ఇసుక\s*మట్టి"),
        re.compile(r"மணல்\s*மண்"),
    ),
    SoilType.LATERITE: (
        re.compile(r"\blaterite(?:\s*soil)?\b", re.I),
        re.compile(r"ಜಂಬಿಟ್ಟಿಗೆ\s*ಮಣ್ಣು|ಲ್ಯಾಟರೈಟ್"),
        re.compile(r"लेटराइट\s*मिट्टी"),
        re.compile(r"లాటరైట్\s*నేల"),
        re.compile(r"சரளை\s*மண்"),
    ),
    SoilType.CLAY: (
        re.compile(r"\bclay(?:ey)?(?:\s*soil)?\b", re.I),
        re.compile(r"ಜೇಡಿ\s*ಮಣ್ಣು"),
        re.compile(r"चिकनी\s*मिट्टी"),
        re.compile(r"బంకమన్ను|జిగురు\s*నేల"),
        re.compile(r"களிமண்"),
    ),
}

_RECOMMENDATION_SECTION_RE = re.compile(
    r"fertilizer\s+recommendation|secondary\s*&\s*micro|general\s+recommendation|"
    r"organic\s+manure|biofertilis|lime\s*/\s*gyp|"
    r"ರಸಗೊಬ್ಬರ\s*ಶಿಫಾರಸು|उर्वरक\s*सिफारिश|ఎరువుల\s*సిఫార్సు|உரப்\s*பரிந்துரை",
    re.I,
)
_PII_CELL_RE = re.compile(
    r"\b(?:farmer|name|address|village|aadhaar|mobile|phone|survey\s*no|khasra|pin)\b",
    re.I,
)
_NUM_RE = re.compile(r"[-+]?\d+(?:,\d+)*(?:\.\d+)?")


class _HtmlTableParser(HTMLParser):
    """Lightweight HTML table extractor preserving rows cleanly without extra dependencies."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._in_table = False
        self._in_row = False
        self._in_cell = False
        self._cur_table: list[list[str]] = []
        self._cur_row: list[str] = []
        self._cur_cell: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "table":
            self._in_table = True
            self._cur_table = []
        elif t == "tr" and self._in_table:
            self._in_row = True
            self._cur_row = []
        elif t in {"td", "th"} and self._in_row:
            self._in_cell = True
            self._cur_cell = []
        elif t == "br" and self._in_cell:
            self._cur_cell.append(" ")

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cur_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"td", "th"} and self._in_cell:
            cell_txt = " ".join("".join(self._cur_cell).split()).strip()
            self._cur_row.append(cell_txt)
            self._in_cell = False
        elif t == "tr" and self._in_row:
            if any(cell for cell in self._cur_row):
                self._cur_table.append(self._cur_row)
            self._in_row = False
        elif t == "table" and self._in_table:
            if self._cur_table:
                self.tables.append(self._cur_table)
            self._in_table = False


def validate_uploaded_image_bytes(
    data: bytes,
    *,
    filename: str = "",
    content_type: str | None = None,
) -> tuple[bool, str | None, str]:
    """Validate image bytes purely in memory (size < 10MB and readable signature)."""
    if not data or len(data) < 64:
        return False, "unreadable_image", "image/jpeg"
    if len(data) >= MAX_SOIL_CARD_BYTES:
        return False, "image_too_large", content_type or "image/jpeg"

    if data.startswith(b"\xff\xd8\xff"):
        # Require non-trivial payload beyond just a fake 3-byte prefix
        return (True, None, "image/jpeg") if len(data) >= 128 else (False, "unreadable_image", "image/jpeg")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return (True, None, "image/png") if len(data) >= 64 else (False, "unreadable_image", "image/png")
    if data.startswith((b"II*\x00", b"MM\x00*")):
        return True, None, "image/tiff"
    if data.startswith(b"%PDF"):
        return (
            (True, None, "application/pdf")
            if b"%%EOF" in data[-2048:] or len(data) >= 256
            else (False, "unreadable_image", "application/pdf")
        )

    _ = filename, content_type
    return False, "unreadable_image", content_type or "image/jpeg"


def _match_param_name(label: str) -> str | None:
    cleaned = " ".join(label.split()).strip()
    if not cleaned:
        return None
    for key, patterns in _PARAM_PATTERNS.items():
        if any(p.search(cleaned) for p in patterns):
            return key
    return None


def _extract_first_number(text: str) -> float | None:
    m = _NUM_RE.search(text or "")
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def extract_soil_card_fields(raw_content: str) -> tuple[dict[str, float], list[str], dict[str, float]]:
    """
    Parse N, P, K, pH, EC, OC and printed card recommendations from Sarvam Vision HTML/MD output.

    Returns (valid_fields, card_recommendations, out_of_range_raw).
    """
    parser = _HtmlTableParser()
    parser.feed(raw_content)

    raw_candidates: dict[str, float] = {}
    card_recs: list[str] = []

    # 1. Inspect structured HTML tables first (exact Parameter -> Test Value column pairing)
    for table in parser.tables:
        flat_header = " ".join(" ".join(r) for r in table[:2])
        is_rec_table = bool(_RECOMMENDATION_SECTION_RE.search(flat_header))

        in_rec_subblock = is_rec_table
        for row in table:
            row_text = " ".join(c for c in row if c).strip()
            if not row_text:
                continue
            if _RECOMMENDATION_SECTION_RE.search(row_text) and len(row) <= 2:
                in_rec_subblock = True
                continue

            if in_rec_subblock:
                # Skip table header rows and blank/unfilled template rows
                lowered = row_text.lower()
                if any(
                    h in lowered
                    for h in (
                        "sl.",
                        "crop & variety",
                        "reference yield",
                        "fertilizer combination",
                        "recommendations for soil applications",
                        "general recommendations",
                        "secondary & micro",
                        "international year of soils",
                        "healthy soils for a healthy life",
                    )
                ):
                    continue
                # Extract non-trivial recommendation value cells (ignoring leading index + empty cells)
                content_cells = [
                    c for c in row if c and not re.fullmatch(r"\d+", c) and not _PII_CELL_RE.search(c)
                ]
                # Require at least one concrete advice value besides just label (e.g. "Organic Manure")
                if len(content_cells) >= 2:
                    rec_line = " — ".join(content_cells)
                    if rec_line not in card_recs:
                        card_recs.append(rec_line)
                continue

            for idx, cell in enumerate(row):
                param = _match_param_name(cell)
                if param and param not in raw_candidates:
                    # Prefer immediate next non-empty value cell so we never read S.No. before Parameter
                    next_cells = row[idx + 1 :]
                    for nxt in next_cells:
                        val = _extract_first_number(nxt)
                        if val is not None:
                            raw_candidates[param] = val
                            break

    # 2. Fallback Markdown / plain text line parser (`| S.No | Parameter | Value |` or `pH : 6.8`)
    for line in raw_content.splitlines():
        if "<tr" in line or "<td" in line or "<th" in line:
            continue
        clean_line = line.strip()
        if not clean_line:
            continue
        if "|" in clean_line:
            cells = [c.strip() for c in clean_line.strip("|").split("|")]
            for idx, cell in enumerate(cells):
                param = _match_param_name(cell)
                if param and param not in raw_candidates:
                    for nxt in cells[idx + 1 :]:
                        val = _extract_first_number(nxt)
                        if val is not None:
                            raw_candidates[param] = val
                            break
        else:
            for key, patterns in _PARAM_PATTERNS.items():
                if key in raw_candidates:
                    continue
                for pat in patterns:
                    m = pat.search(clean_line)
                    if m:
                        tail = clean_line[m.end() :]
                        val = _extract_first_number(tail)
                        if val is not None:
                            raw_candidates[key] = val
                            break

    valid_fields: dict[str, float] = {}
    out_of_range: dict[str, float] = {}
    for field, val in raw_candidates.items():
        lo, hi = FIELD_BOUNDS[field]
        if lo <= val <= hi:
            valid_fields[field] = round(val, 2)
        else:
            out_of_range[field] = val

    detected_soil: SoilType | None = None
    for s_type, patterns in _SOIL_TYPE_PATTERNS.items():
        if any(p.search(raw_content) for p in patterns):
            detected_soil = s_type
            break

    return valid_fields, card_recs[:12], out_of_range, detected_soil


async def parse_soil_card_image(
    image_bytes: bytes,
    *,
    filename: str = "soil_card.jpg",
    content_type: str | None = None,
    lang: LangCode = "en",
    registry: ProviderRegistry,
) -> SoilCardParseResponse:
    """Parse a Soil Health Card image strictly in memory with 20s timeout and manual fallback."""
    now_iso = datetime.now(UTC).isoformat()
    ok, fail_reason, safe_mime = validate_uploaded_image_bytes(
        image_bytes, filename=filename, content_type=content_type
    )
    if not ok:
        return SoilCardParseResponse(
            status="unavailable",
            fallback="manual",
            fallback_reason=fail_reason,
            language=lang,
            confidence=0.0,
            fetched_at=now_iso,
        )

    if not registry.sarvam.configured:
        return SoilCardParseResponse(
            status="unavailable",
            fallback="manual",
            fallback_reason="sarvam_unconfigured",
            language=lang,
            confidence=0.0,
            fetched_at=now_iso,
        )

    try:
        doc_res = await asyncio.wait_for(
            registry.sarvam.parse_document(
                image_bytes,
                filename=filename or "soil_card.jpg",
                content_type=safe_mime,
                language=LANG_TO_BCP47[lang],
                output_format="md",
                poll_interval_s=0.4,
                max_polls=42,
            ),
            timeout=SOIL_CARD_TIMEOUT_SECONDS,
        )
    except TimeoutError:
        return SoilCardParseResponse(
            status="unavailable",
            fallback="manual",
            fallback_reason="timeout",
            language=lang,
            confidence=0.0,
            fetched_at=now_iso,
        )
    except ProviderError:
        return SoilCardParseResponse(
            status="unavailable",
            fallback="manual",
            fallback_reason="vision_provider_error",
            language=lang,
            confidence=0.0,
            fetched_at=now_iso,
        )

    valid_fields, card_recs, out_of_range, detected_soil = extract_soil_card_fields(doc_res.data.content)
    uncertain: list[SoilCardUncertainField] = []
    for fld in CORE_ML_FIELDS:
        if fld in out_of_range:
            lo, hi = FIELD_BOUNDS[fld]
            uncertain.append(
                SoilCardUncertainField(
                    field=fld,  # type: ignore[arg-type]
                    reason="out_of_range",
                    detail=f"Parsed value {out_of_range[fld]} outside allowed range [{lo}, {hi}].",
                )
            )
        elif fld not in valid_fields:
            uncertain.append(
                SoilCardUncertainField(
                    field=fld,  # type: ignore[arg-type]
                    reason="missing",
                    detail="Value was blank or unreadable on card; please enter or confirm manually.",
                )
            )
    for opt_fld in ("ec", "organic_carbon"):
        if opt_fld in out_of_range:
            lo, hi = FIELD_BOUNDS[opt_fld]
            uncertain.append(
                SoilCardUncertainField(
                    field=opt_fld,  # type: ignore[arg-type]
                    reason="out_of_range",
                    detail=f"Parsed value {out_of_range[opt_fld]} outside allowed range [{lo}, {hi}].",
                )
            )

    core_found = sum(1 for f in CORE_ML_FIELDS if f in valid_fields)
    penalty = 0.1 * len(out_of_range)
    confidence = round(max(0.0, min(0.96, (core_found / 4.0) * 0.92 - penalty)), 2)

    if core_found == 0 and "ec" not in valid_fields and "organic_carbon" not in valid_fields:
        status: Any = "partial" if doc_res.data.content.strip() else "unavailable"
        fallback: Any = "manual"
        fallback_reason: str | None = "no_values_extracted"
    elif core_found < 4 or out_of_range:
        status = "partial"
        fallback = None
        fallback_reason = None
    else:
        status = "ok"
        fallback = None
        fallback_reason = None

    return SoilCardParseResponse(
        status=status,
        fallback=fallback,
        fallback_reason=fallback_reason,
        language=lang,
        n=valid_fields.get("n"),
        p=valid_fields.get("p"),
        k=valid_fields.get("k"),
        ph=valid_fields.get("ph"),
        ec=valid_fields.get("ec"),
        organic_carbon=valid_fields.get("organic_carbon"),
        soil_type=detected_soil,
        card_recommendations=card_recs,
        recommendations_label="from your card",
        confidence=confidence,
        uncertain_fields=uncertain,
        fetched_at=now_iso,
        in_memory_only=True,
    )
