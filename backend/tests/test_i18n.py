"""Tests for strict 5-language scope, /v1/languages, 422 rejections, and synonym matchers."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import REPO_ROOT, Settings
from app.main import create_app
from app.services.synonyms import match_synonyms

SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_language_scope  # noqa: E402


def _offline_transport() -> httpx.MockTransport:
    return httpx.MockTransport(lambda req: httpx.Response(200, json={"status": "ok", "data": []}))


def _client(tmp_path: Path) -> TestClient:
    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "i18n.db")),
        provider_transport=_offline_transport(),
    )
    return TestClient(app)


def test_get_languages_returns_exact_five(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        resp = client.get("/v1/languages")
        assert resp.status_code == 200
        langs = resp.json()["languages"]
        codes = [item["code"] for item in langs]
        assert codes == ["en", "kn", "hi", "te", "ta"]
        reviewed_map = {item["code"]: item["reviewed"] for item in langs}
        assert reviewed_map == {"en": True, "kn": False, "hi": False, "te": False, "ta": False}
        for item in langs:
            assert len(item["stt"]) >= 1
            assert len(item["tts"]) >= 1


@pytest.mark.parametrize("bad_lang", ["ml", "mr", "bn", "gu", "fr", "es"])
def test_schema_rejects_other_languages_with_422(tmp_path: Path, bad_lang: str) -> None:
    with _client(tmp_path) as client:
        r_rec = client.post(
            "/v1/recommend",
            json={
                "soil": "black",
                "season": "kharif",
                "rain": "medium",
                "water": "rainfed",
                "locale": bad_lang,
            },
        )
        assert r_rec.status_code == 422

        r_speak = client.post("/v1/voice/speak", json={"text": "hello", "lang": bad_lang})
        assert r_speak.status_code == 422

        r_und = client.post("/v1/understand", json={"transcript": "black soil", "lang": bad_lang})
        assert r_und.status_code == 422

        r_tr = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("clip.wav", b"RIFF0000WAVEfmt ", "audio/wav")},
            data={"lang": bad_lang},
        )
        assert r_tr.status_code == 422


@pytest.mark.parametrize(
    ("lang", "text", "expected"),
    [
        (
            "en",
            "I have regur soil in kharif with medium rain and borewell",
            {"soil": "black", "season": "kharif", "rain": "medium", "water": "borewell"},
        ),
        (
            "kn",
            "ಕಪ್ಪು ಮಣ್ಣು ಮುಂಗಾರು ಮಧ್ಯಮ ಮಳೆ ಬೋರ್‌ವೆಲ್",
            {"soil": "black", "season": "kharif", "rain": "medium", "water": "borewell"},
        ),
        (
            "hi",
            "काली मिट्टी खरीफ मध्यम बारिश बोरवेल",
            {"soil": "black", "season": "kharif", "rain": "medium", "water": "borewell"},
        ),
        (
            "te",
            "నల్ల రేగడి ఖరీఫ్ మధ్యస్థ వర్షం బోర్‌వెల్",
            {"soil": "black", "season": "kharif", "rain": "medium", "water": "borewell"},
        ),
        (
            "ta",
            "கரிசல் மண் கரீப் மிதமான மழை ஆழ்துளை கிணறு",
            {"soil": "black", "season": "kharif", "rain": "medium", "water": "borewell"},
        ),
        (
            "en",
            "karisu soil rabi low rainfall maanavari",
            {"soil": "black", "season": "rabi", "rain": "low", "water": "rainfed"},
        ),
    ],
)
def test_synonym_matchers_all_five_languages(lang: str, text: str, expected: dict[str, str]) -> None:
    res = match_synonyms(text, lang)  # type: ignore[arg-type]
    for k, v in expected.items():
        assert res.selected[k] == v


def test_synonym_files_marked_needs_review() -> None:
    syn_dir = REPO_ROOT / "backend" / "app" / "data" / "synonyms"
    for code in ("en", "kn", "hi", "te", "ta"):
        data = json.loads((syn_dir / f"{code}.json").read_text(encoding="utf-8"))
        assert data["_meta"]["needs_review"] is True
        assert data["_meta"]["verification"] == "TODO-VERIFY"
        assert data["_meta"]["source"]


def test_language_scope_script_detects_disallowed_font(tmp_path: Path, monkeypatch) -> None:
    # Ensure check_language_scope passes once te/ta i18n exist, and flags bad fonts
    css = REPO_ROOT / "frontend" / "src" / "index.css"
    assert "Anek+Bangla" not in css.read_text(encoding="utf-8")
    assert "Anek+Gujarati" not in css.read_text(encoding="utf-8")
    assert "Anek+Malayalam" not in css.read_text(encoding="utf-8")

    # Simulate checking a bad font string via regex check
    bad_repo = tmp_path / "repo"
    (bad_repo / "backend" / "app" / "data" / "synonyms").mkdir(parents=True)
    (bad_repo / "frontend" / "src" / "i18n").mkdir(parents=True)
    (bad_repo / "backend" / "app" / "data" / "languages.json").write_text(
        json.dumps({"languages": [{"code": c} for c in ("en", "kn", "hi", "te", "ta")]}),
        encoding="utf-8",
    )
    for c in ("en", "kn", "hi", "te", "ta"):
        (bad_repo / "frontend" / "src" / "i18n" / f"{c}.json").write_text("{}", encoding="utf-8")
        (bad_repo / "backend" / "app" / "data" / "synonyms" / f"{c}.json").write_text("{}", encoding="utf-8")
    (bad_repo / "frontend" / "src" / "index.css").write_text("font-family: 'Anek Bangla';", encoding="utf-8")

    monkeypatch.setattr(check_language_scope, "REPO_ROOT", bad_repo)
    violations = check_language_scope.check_language_scope()
    assert any("Anek Bangla" in v for v in violations)
