"""Enforce strict 5-language scope (en, kn, hi, te, ta) across the repository."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ALLOWED_LANGS = {"en", "kn", "hi", "te", "ta"}
ALLOWED_ANEK_FONTS = {
    "Anek Latin",
    "Anek Kannada",
    "Anek Devanagari",
    "Anek Telugu",
    "Anek Tamil",
}


def check_language_scope() -> list[str]:
    """Return a list of violation strings; empty list means PASS."""
    violations: list[str] = []

    # 1. backend/app/data/languages.json
    langs_path = REPO_ROOT / "backend" / "app" / "data" / "languages.json"
    if not langs_path.is_file():
        violations.append("Missing backend/app/data/languages.json")
    else:
        data = json.loads(langs_path.read_text(encoding="utf-8"))
        codes = {
            str(item.get("code", "")).strip() for item in data.get("languages", [])
        }
        if codes != ALLOWED_LANGS:
            violations.append(
                f"languages.json codes {sorted(codes)} != {sorted(ALLOWED_LANGS)}"
            )

    # 2. frontend/src/i18n/
    i18n_dir = REPO_ROOT / "frontend" / "src" / "i18n"
    if not i18n_dir.is_dir():
        violations.append("Missing frontend/src/i18n directory")
    else:
        json_stems = {p.stem for p in i18n_dir.glob("*.json")}
        extra = json_stems - ALLOWED_LANGS
        missing = ALLOWED_LANGS - json_stems
        if extra:
            violations.append(f"Disallowed i18n files: {sorted(extra)}")
        if missing:
            violations.append(f"Missing i18n files: {sorted(missing)}")

    # 3. backend/app/data/synonyms/
    syn_dir = REPO_ROOT / "backend" / "app" / "data" / "synonyms"
    if not syn_dir.is_dir():
        violations.append("Missing backend/app/data/synonyms directory")
    else:
        syn_stems = {p.stem for p in syn_dir.glob("*.json")}
        extra = syn_stems - ALLOWED_LANGS
        missing = ALLOWED_LANGS - syn_stems
        if extra:
            violations.append(f"Disallowed synonym files: {sorted(extra)}")
        if missing:
            violations.append(f"Missing synonym files: {sorted(missing)}")

    # 4. Font imports / declarations in frontend/src/index.css and frontend/index.html
    for font_file in (
        REPO_ROOT / "frontend" / "src" / "index.css",
        REPO_ROOT / "frontend" / "index.html",
    ):
        if font_file.is_file():
            text = font_file.read_text(encoding="utf-8")
            found_fonts = {
                m.replace("+", " ") for m in re.findall(r"Anek[\s+][A-Za-z]+", text)
            }
            disallowed_fonts = found_fonts - ALLOWED_ANEK_FONTS
            if disallowed_fonts:
                violations.append(
                    f"Disallowed Anek fonts in {font_file.relative_to(REPO_ROOT)}: {sorted(disallowed_fonts)}"
                )

    # 5. backend/app/data/crops.json & day_advice.json
    crops_path = REPO_ROOT / "backend" / "app" / "data" / "crops.json"
    if crops_path.is_file():
        crops_data = json.loads(crops_path.read_text(encoding="utf-8"))
        for crop in crops_data.get("crops", []):
            name_keys = set(crop.get("names", {}).keys())
            caution_keys = {
                k
                for k in crop.get("cautions", {})
                if k not in {"verification", "source"}
            }
            if name_keys - ALLOWED_LANGS:
                violations.append(
                    f"Crop {crop.get('id')} has disallowed names keys: {sorted(name_keys - ALLOWED_LANGS)}"
                )
            if caution_keys - ALLOWED_LANGS:
                violations.append(
                    f"Crop {crop.get('id')} has disallowed cautions keys: {sorted(caution_keys - ALLOWED_LANGS)}"
                )

    # 6. backend/tests/ — forbid disallowed BCP-47 language codes (e.g., ml-IN, mr-IN, bn-IN, gu-IN, pa-IN, or-IN)
    tests_dir = REPO_ROOT / "backend" / "tests"
    disallowed_bcp47 = re.compile(r"\b(?:ml|mr|bn|gu|pa|or|as|ur|ks|ne|sd|sa)-IN\b")
    if tests_dir.is_dir():
        for py_file in tests_dir.rglob("*.py"):
            content = py_file.read_text(encoding="utf-8")
            hits = disallowed_bcp47.findall(content)
            if hits:
                violations.append(
                    f"Disallowed BCP-47 language codes {hits} in {py_file.name}"
                )

    return violations


def main() -> int:
    violations = check_language_scope()
    if violations:
        for v in violations:
            print(f"FAIL: {v}", file=sys.stderr)
        return 1
    print("OK: strict 5-language scope (en, kn, hi, te, ta) verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
