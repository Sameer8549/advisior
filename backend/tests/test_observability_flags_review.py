"""Tests for observability, Sentry scrubber, /v1/version, feature flags, and expert review."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.observability import (
    SecretRedactingFilter,
    init_optional_sentry,
    make_sentry_before_send,
)
from app.services.expert_review import scan_todo_verify_items
from app.services.feature_flags import load_feature_flags_config, resolve_feature_flags


def test_secret_redacting_filter_and_sentry_scrubber():
    secret = "super_secret_token_98765"
    flt = SecretRedactingFilter([secret])
    rec = logging.LogRecord("advisior.test", logging.INFO, "", 0, f"leak={secret}", None, None)
    assert flt.filter(rec) is True
    assert secret not in rec.getMessage()
    assert "[REDACTED]" in rec.getMessage()

    before_send = make_sentry_before_send([secret])
    event = {
        "user": {"id": "farmer1", "ip_address": "1.2.3.4", "phone": "+919876543210"},
        "request": {
            "data": {"audio_base64": "AAAA", "transcript": "my secret field"},
            "cookies": {"sid": "abc"},
            "query_string": "lat=12.97&lon=77.59",
            "headers": {"Authorization": f"Bearer {secret}", "X-Review-Token": secret},
        },
        "extra": {"audio": "rawbytes", "image": "pngbytes", "note": f"val={secret}"},
    }
    scrubbed = before_send(event)
    assert scrubbed is not None
    assert "user" not in scrubbed
    assert "data" not in scrubbed["request"]
    assert "cookies" not in scrubbed["request"]
    assert "query_string" not in scrubbed["request"]
    assert scrubbed["request"]["headers"]["Authorization"] == "[REDACTED]"
    assert scrubbed["request"]["headers"]["X-Review-Token"] == "[REDACTED]"
    assert scrubbed["extra"]["audio"] == "[REDACTED]"
    assert scrubbed["extra"]["image"] == "[REDACTED]"
    assert secret not in str(scrubbed)


def test_sentry_disabled_by_default_and_version_endpoint(tmp_path: Path):
    cfg = Settings(DB_PATH=str(tmp_path / "obs.db"), SENTRY_ENABLED=False, SENTRY_DSN="")
    assert init_optional_sentry(cfg)["enabled"] is False

    app = create_app(cfg)
    with TestClient(app) as client:
        r = client.get("/v1/version")
        assert r.status_code == 200
        body = r.json()
        assert body["service"] == "advisior-backend"
        assert body["git_sha"]
        assert body["rules_version"]
        assert "crops.json" in body["data_versions"]
        assert "crop_ml" in body["models"]
        assert body["sentry_enabled"] is False


def test_feature_flags_all_default_off_and_endpoint(tmp_path: Path):
    ff_cfg = load_feature_flags_config()
    assert len(ff_cfg.flags) >= 10
    for item in ff_cfg.flags:
        assert item.default is False
        assert item.enabled is False

    cfg = Settings(
        DB_PATH=str(tmp_path / "flags.db"),
        FEATURE_FLAGS_OVERRIDES_JSON='{"ask_trends_tool": true, "expert_review_console": true}',
    )
    resolved = resolve_feature_flags(cfg, ff_cfg)
    assert resolved["flags"]["ask_trends_tool"] is True
    # Security-gated flag MUST stay False without env flag + token
    assert resolved["flags"]["expert_review_console"] is False

    app = create_app(cfg)
    with TestClient(app) as client:
        r = client.get("/v1/flags")
        assert r.status_code == 200
        assert r.json()["flags"]["ask_trends_tool"] is True
        assert r.json()["flags"]["expert_review_console"] is False


def test_expert_review_console_auth_audit_export_and_badge(tmp_path: Path):
    # Disabled by default -> 404
    cfg_off = Settings(DB_PATH=str(tmp_path / "rev_off.db"), EXPERT_REVIEW_ENABLED=False)
    app_off = create_app(cfg_off)
    with TestClient(app_off) as client:
        assert client.get("/v1/review/items").status_code == 404
        assert client.get("/v1/review/badge").json() == {"approved": False}

    # Enabled with token
    review_token = "tok_review_test_only_123456"
    cfg_on = Settings(
        DB_PATH=str(tmp_path / "rev_on.db"),
        EXPERT_REVIEW_ENABLED=True,
        EXPERT_REVIEW_TOKEN=review_token,
    )
    app_on = create_app(cfg_on)
    scanned = scan_todo_verify_items()
    assert len(scanned) > 0
    first_id = scanned[0]["item_id"]

    with TestClient(app_on) as client:
        # Missing/wrong token -> 401
        assert client.get("/v1/review/items").status_code == 401
        assert (
            client.get("/v1/review/items", headers={"X-Review-Token": "wrong"}).status_code == 401
        )
        # Badge stays false until approved sign-off
        assert client.get("/v1/review/badge").json()["approved"] is False

        headers = {"X-Review-Token": review_token}
        listing = client.get("/v1/review/items", headers=headers)
        assert listing.status_code == 200
        assert listing.json()["total"] == len(scanned)

        # Approve + record sign-off
        dec = client.post(
            f"/v1/review/items/{first_id}",
            headers=headers,
            json={
                "action": "approved",
                "reviewer_name": "Dr. Test Agronomist",
                "institution": "UAS Bengaluru",
                "notes": "Verified against ICAR table.",
                "record_signoff": True,
            },
        )
        assert dec.status_code == 200
        assert dec.json()["item"]["status"] == "approved"

        # Audit log records decision without leaking review token
        aud = client.get("/v1/review/audit", headers=headers)
        assert aud.status_code == 200
        assert aud.json()["count"] == 1
        assert review_token not in str(aud.json())

        # Export pack is well-formed
        exp = client.get("/v1/review/export", headers=headers)
        assert exp.status_code == 200
        assert exp.json()["summary"]["approved"] == 1

        # Public badge now reflects human approval
        badge = client.get("/v1/review/badge").json()
        assert badge["approved"] is True
        assert badge["reviewer_name"] == "Dr. Test Agronomist"
        assert badge["institution"] == "UAS Bengaluru"
