"""Translate UI copy and backend 5-language assets via Sarvam Translate.

- Source of truth: frontend/src/i18n/en.json
- Preserves {placeholders} across translations
- Caches translations on disk (backend/app/data/.i18n_translate_cache.json)
- Never overwrites files marked reviewed: true in backend/app/data/languages.json
- Writes _meta.machine_translated = true on machine-translated files
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
DATA_DIR = BACKEND_DIR / "app" / "data"
I18N_DIR = REPO_ROOT / "frontend" / "src" / "i18n"
CACHE_PATH = DATA_DIR / ".i18n_translate_cache.json"
LANGUAGES_PATH = DATA_DIR / "languages.json"

ALLOWED_LANGS = ("en", "kn", "hi", "te", "ta")
PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_.:]+\}")
NON_TRANSLATE_KEYS = {"value", "id", "icon", "tone", "key"}


def _mask_placeholders(text: str) -> tuple[str, list[str]]:
    tokens: list[str] = []

    def _repl(match: re.Match[str]) -> str:
        idx = len(tokens)
        tokens.append(match.group(0))
        return f"__PH_{idx}__"

    return PLACEHOLDER_RE.sub(_repl, text), tokens


def _unmask_placeholders(text: str, tokens: list[str]) -> str:
    out = text
    for idx, original in enumerate(tokens):
        out = out.replace(f"__PH_{idx}__", original)
        out = out.replace(f"__ph_{idx}__", original)
    return out


def _load_cache() -> dict[str, str]:
    if CACHE_PATH.is_file():
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    return {}


def _save_cache(cache: dict[str, str]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def translate_text(
    text: str,
    target_bcp47: str,
    *,
    api_key: str,
    cache: dict[str, str],
    client: httpx.Client,
) -> str:
    if not text.strip():
        return text
    masked, tokens = _mask_placeholders(text)
    key = hashlib.sha256(f"{masked}|{target_bcp47}".encode()).hexdigest()
    if key in cache:
        return _unmask_placeholders(cache[key], tokens)

    resp = client.post(
        "https://api.sarvam.ai/translate",
        headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
        json={
            "input": masked,
            "source_language_code": "en-IN",
            "target_language_code": target_bcp47,
            "model": "sarvam-translate:v1",
        },
        timeout=20.0,
    )
    resp.raise_for_status()
    translated_masked = str(resp.json().get("translated_text", masked))
    cache[key] = translated_masked
    return _unmask_placeholders(translated_masked, tokens)


def _merge_tree(
    en_node: Any,
    existing_node: Any,
    target_bcp47: str,
    *,
    api_key: str,
    cache: dict[str, str],
    client: httpx.Client,
) -> Any:
    if isinstance(en_node, str):
        if isinstance(existing_node, str) and existing_node.strip():
            return existing_node
        return translate_text(
            en_node, target_bcp47, api_key=api_key, cache=cache, client=client
        )

    if isinstance(en_node, list):
        existing_list = existing_node if isinstance(existing_node, list) else []
        out_list = []
        for idx, item in enumerate(en_node):
            ex_item = existing_list[idx] if idx < len(existing_list) else None
            out_list.append(
                _merge_tree(
                    item,
                    ex_item,
                    target_bcp47,
                    api_key=api_key,
                    cache=cache,
                    client=client,
                )
            )
        return out_list

    if isinstance(en_node, dict):
        existing_dict = existing_node if isinstance(existing_node, dict) else {}
        out_dict: dict[str, Any] = {}
        for k, v in en_node.items():
            if k == "_meta":
                continue
            if k in NON_TRANSLATE_KEYS:
                out_dict[k] = v
                continue
            out_dict[k] = _merge_tree(
                v,
                existing_dict.get(k),
                target_bcp47,
                api_key=api_key,
                cache=cache,
                client=client,
            )
        return out_dict

    return en_node


def translate_frontend_i18n(
    api_key: str, cache: dict[str, str], client: httpx.Client
) -> None:
    en_path = I18N_DIR / "en.json"
    en_data = json.loads(en_path.read_text(encoding="utf-8"))
    langs_cfg = json.loads(LANGUAGES_PATH.read_text(encoding="utf-8"))["languages"]

    for entry in langs_cfg:
        code = entry["code"]
        if code not in ALLOWED_LANGS:
            raise RuntimeError(f"Disallowed language code in languages.json: {code!r}")
        if code == "en" or entry.get("reviewed") is True:
            continue

        out_path = I18N_DIR / f"{code}.json"
        existing: dict[str, Any] = {}
        if out_path.is_file():
            existing = json.loads(out_path.read_text(encoding="utf-8"))
            if (
                isinstance(existing.get("_meta"), dict)
                and existing["_meta"].get("reviewed") is True
            ):
                print(f"Skipping reviewed file {out_path.name}")
                continue

        merged = _merge_tree(
            en_data,
            existing,
            entry["bcp47"],
            api_key=api_key,
            cache=cache,
            client=client,
        )
        preserved_verbatim = bool(
            isinstance(existing.get("_meta"), dict)
            and existing["_meta"].get("preserved_verbatim")
        )
        final_obj = {
            "_meta": {
                "lang": code,
                "reviewed": False,
                "machine_translated": True,
                "preserved_verbatim": preserved_verbatim,
            },
            **merged,
        }
        out_path.write_text(
            json.dumps(final_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Wrote {out_path.relative_to(REPO_ROOT)}")


def translate_backend_assets(
    api_key: str, cache: dict[str, str], client: httpx.Client
) -> None:
    langs_cfg = {
        e["code"]: e["bcp47"]
        for e in json.loads(LANGUAGES_PATH.read_text(encoding="utf-8"))["languages"]
    }

    # 1. crops.json names & cautions -> en, kn, hi, te, ta
    crops_path = DATA_DIR / "crops.json"
    crops_data = json.loads(crops_path.read_text(encoding="utf-8"))
    for crop in crops_data.get("crops", []):
        en_name = crop["names"]["en"]
        en_caution = crop["cautions"]["en"]
        for code in ("kn", "hi", "te", "ta"):
            if not str(crop["names"].get(code, "")).strip():
                crop["names"][code] = translate_text(
                    en_name,
                    langs_cfg[code],
                    api_key=api_key,
                    cache=cache,
                    client=client,
                )
            if not str(crop["cautions"].get(code, "")).strip():
                crop["cautions"][code] = translate_text(
                    en_caution,
                    langs_cfg[code],
                    api_key=api_key,
                    cache=cache,
                    client=client,
                )
    crops_path.write_text(
        json.dumps(crops_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Updated backend/app/data/crops.json for all 5 languages")

    # 2. day_advice.json messages -> en, kn, hi, te, ta
    advice_path = DATA_DIR / "day_advice.json"
    advice_data = json.loads(advice_path.read_text(encoding="utf-8"))
    for msg_map in advice_data.get("messages", {}).values():
        en_msg = msg_map["en"]
        for code in ("kn", "hi", "te", "ta"):
            if not str(msg_map.get(code, "")).strip():
                msg_map[code] = translate_text(
                    en_msg, langs_cfg[code], api_key=api_key, cache=cache, client=client
                )
    advice_path.write_text(
        json.dumps(advice_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Updated backend/app/data/day_advice.json for all 5 languages")

    # 3. reasons.json localized templates -> locales.{en,kn,hi,te,ta}
    reasons_path = DATA_DIR / "reasons.json"
    reasons_data = json.loads(reasons_path.read_text(encoding="utf-8"))
    en_templates = {
        "fit_labels": reasons_data["fit_labels"],
        "rain_descriptions": reasons_data["rain_descriptions"],
        "labels": reasons_data["labels"],
        "facts": reasons_data.get(
            "facts", {"sow": "Sow", "harvest": "Harvest", "water": "Water"}
        ),
        "summary": reasons_data["summary"],
        "why_factors": reasons_data["why_factors"],
        "excluded": reasons_data["excluded"],
        "improve": reasons_data["improve"],
    }
    locales_map = reasons_data.setdefault("locales", {})
    locales_map["en"] = en_templates
    for code in ("kn", "hi", "te", "ta"):
        existing_loc = locales_map.get(code, {})
        locales_map[code] = _merge_tree(
            en_templates,
            existing_loc,
            langs_cfg[code],
            api_key=api_key,
            cache=cache,
            client=client,
        )
    reasons_data["locales_meta"] = {
        "verification": "TODO-VERIFY",
        "source": "sarvam-translate:v1 from English templates",
    }
    reasons_path.write_text(
        json.dumps(reasons_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Updated backend/app/data/reasons.json for all 5 languages")


def main() -> int:
    load_dotenv(BACKEND_DIR / ".env")
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        print(
            "ERROR: SARVAM_API_KEY is not set in backend/.env or environment.",
            file=sys.stderr,
        )
        return 1

    cache = _load_cache()
    try:
        with httpx.Client() as client:
            translate_frontend_i18n(api_key, cache, client)
            translate_backend_assets(api_key, cache, client)
    finally:
        _save_cache(cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
