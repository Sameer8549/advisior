"""Deterministic 5-language synonym matcher for soil, season, rain, and water."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.config import DATA_DIR
from app.schemas import SUPPORTED_LANGS, LangCode

SYNONYMS_DIR = DATA_DIR / "synonyms"
_DIMENSIONS = ("soil", "season", "rain", "water")


@dataclass
class SynonymMatchResult:
    matches: dict[str, list[str]]
    selected: dict[str, str | None]
    ambiguous_fields: list[str]


def _normalize_text(text: str) -> str:
    lowered = text.lower().strip()
    # Keep Indic Unicode characters + Latin alphanumeric + spaces
    cleaned = re.sub(r"[^\w\s\u0900-\u097F\u0B80-\u0BFF\u0C00-\u0C7F\u0C80-\u0CFF]", " ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()


def _contains_term(haystack: str, term: str) -> bool:
    norm_term = _normalize_text(term)
    if not norm_term:
        return False
    # For pure ASCII terms use word boundaries so 'red' doesn't match 'rainfed'
    if norm_term.isascii():
        return bool(re.search(rf"\b{re.escape(norm_term)}\b", haystack))
    return norm_term in haystack


def load_synonyms(lang: LangCode, synonyms_dir: Path = SYNONYMS_DIR) -> dict[str, dict[str, list[str]]]:
    """Load synonym dictionary for one of the 5 supported languages."""
    if lang not in SUPPORTED_LANGS:
        raise ValueError(f"Unsupported language code: {lang!r}")
    path = synonyms_dir / f"{lang}.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {dim: raw.get(dim, {}) for dim in _DIMENSIONS}


def match_synonyms(
    text: str,
    lang: LangCode,
    *,
    translated_en: str | None = None,
    synonyms_dir: Path = SYNONYMS_DIR,
) -> SynonymMatchResult:
    """Match transcript (and optional English translation) deterministically against synonyms."""
    lang_dict = load_synonyms(lang, synonyms_dir)
    en_dict = load_synonyms("en", synonyms_dir) if lang != "en" else lang_dict

    haystacks = [_normalize_text(text)]
    if translated_en and translated_en.strip():
        haystacks.append(_normalize_text(translated_en))

    matches: dict[str, list[str]] = {dim: [] for dim in _DIMENSIONS}
    for dim in _DIMENSIONS:
        found: list[str] = []
        combined_map: dict[str, list[str]] = {}
        for enum_val, terms in lang_dict.get(dim, {}).items():
            combined_map.setdefault(enum_val, []).extend(terms)
        if en_dict is not lang_dict:
            for enum_val, terms in en_dict.get(dim, {}).items():
                combined_map.setdefault(enum_val, []).extend(terms)

        for enum_val, terms in combined_map.items():
            if any(_contains_term(h, term) for h in haystacks for term in terms):
                if enum_val not in found:
                    found.append(enum_val)
        matches[dim] = found

    selected: dict[str, str | None] = {}
    ambiguous: list[str] = []
    for dim, found in matches.items():
        if len(found) == 1:
            selected[dim] = found[0]
        elif len(found) > 1:
            selected[dim] = None
            ambiguous.append(dim)
        else:
            selected[dim] = None

    return SynonymMatchResult(matches=matches, selected=selected, ambiguous_fields=ambiguous)
