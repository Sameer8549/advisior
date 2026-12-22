"""Unit tests for scripts/check_license.py."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent.parent.parent / "scripts" / "check_license.py"


def _load_guard():
    spec = importlib.util.spec_from_file_location("check_license", SCRIPT_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _seed_valid_repo(root: Path) -> None:
    (root / "LICENSE").write_text(
        "MIT License\n\nCopyright (c) 2026 Abdul Sameer\n\nPermission is hereby granted...\n",
        encoding="utf-8",
    )
    (root / "package.json").write_text(json.dumps({"name": "root", "license": "MIT"}), encoding="utf-8")
    fe = root / "frontend"
    fe.mkdir(parents=True, exist_ok=True)
    (fe / "package.json").write_text(json.dumps({"name": "fe", "license": "MIT"}), encoding="utf-8")


def test_check_license_passes_on_real_repo() -> None:
    mod = _load_guard()
    assert mod.check_repo_license() == []


def test_check_license_detects_missing_and_mismatched_files(tmp_path: Path) -> None:
    mod = _load_guard()
    assert mod.check_repo_license(tmp_path)  # empty dir fails

    _seed_valid_repo(tmp_path)
    assert mod.check_repo_license(tmp_path) == []

    # Wrong holder
    (tmp_path / "LICENSE").write_text("MIT License\n\nCopyright (c) 2026 Someone Else\n", encoding="utf-8")
    errs = mod.check_repo_license(tmp_path)
    assert any("Copyright (c) 2026 Abdul Sameer" in e for e in errs)

    # Wrong header
    (tmp_path / "LICENSE").write_text("Apache License\n\nCopyright (c) 2026 Abdul Sameer\n", encoding="utf-8")
    errs = mod.check_repo_license(tmp_path)
    assert any("MIT License" in e for e in errs)

    # Wrong frontend package.json license
    _seed_valid_repo(tmp_path)
    (tmp_path / "frontend" / "package.json").write_text(
        json.dumps({"name": "fe", "license": "UNLICENSED"}), encoding="utf-8"
    )
    errs = mod.check_repo_license(tmp_path)
    assert any("frontend/package.json" in e for e in errs)
