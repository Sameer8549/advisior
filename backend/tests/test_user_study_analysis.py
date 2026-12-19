"""Unit tests for scripts/analyze_user_study.py (synthetic fixtures strictly in tests/)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "analyze_user_study.py"
_SPEC = importlib.util.spec_from_file_location("analyze_user_study", SCRIPT_PATH)
assert _SPEC and _SPEC.loader
MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MOD)


def _sample_row(
    pid: str, lang: str, sus_vals: list[int], success: int = 1, notes: str = ""
) -> dict[str, str]:
    row = {
        "participant_id": pid,
        "cohort": "farmer",
        "language": lang,
        "device_type": "android",
        "notes_no_pii": notes,
    }
    for t in range(1, 6):
        row[f"t{t}_success"] = str(success)
        row[f"t{t}_sec"] = str(20 + t * 5)
    for i, v in enumerate(sus_vals, start=1):
        row[f"sus_q{i}"] = str(v)
    for i in range(1, 6):
        row[f"trust_q{i}"] = "4"
    return row


def test_sus_hand_computed_and_empty_template():
    # Perfect SUS: odd=5, even=1 -> 10 * 4 * 2.5 = 100.0
    perfect = _sample_row("P01", "en", [5, 1, 5, 1, 5, 1, 5, 1, 5, 1])
    assert MOD.compute_sus_score(perfect) == 100.0

    # Neutral SUS: all 3 -> 10 * 2 * 2.5 = 50.0
    neutral = _sample_row("P02", "kn", [3] * 10)
    assert MOD.compute_sus_score(neutral) == 50.0

    # Template CSV must remain empty (headers only, zero fake rows)
    tmpl = Path(__file__).resolve().parents[2] / "docs" / "user_study" / "study_data_template.csv"
    lines = [ln for ln in tmpl.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1


def test_analyze_rows_ci_and_pii_guard():
    rows = [
        _sample_row("P01", "en", [5, 1, 5, 1, 5, 1, 5, 1, 5, 1], success=1),
        _sample_row("P02", "kn", [4, 2, 4, 2, 4, 2, 4, 2, 4, 2], success=1),
        _sample_row("P03", "hi", [4, 2, 5, 2, 4, 2, 5, 2, 4, 2], success=0),
    ]
    res = MOD.analyze_rows(rows)
    assert res["n"] == 3
    assert res["sus"]["ci_95"][0] <= res["sus"]["mean"] <= res["sus"]["ci_95"][1]
    assert res["tasks"]["T1"]["successes"] == 2
    assert 0.0 < res["tasks"]["T1"]["wilson_95_ci"][0] < res["tasks"]["T1"]["wilson_95_ci"][1] <= 1.0

    # Rejects phone/email PII
    bad = _sample_row("P04", "ta", [4] * 10, notes="call 9876543210")
    with pytest.raises(ValueError, match="PII detected"):
        MOD.analyze_rows([bad])
    bad_lang = _sample_row("P05", "ml", [4] * 10)
    with pytest.raises(ValueError, match="Invalid language"):
        MOD.analyze_rows([bad_lang])
