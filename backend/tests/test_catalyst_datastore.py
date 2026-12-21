"""Unit tests for CatalystDataStoreAdapter using an in-memory mocked Catalyst REST/ZCQL transport."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.config import Settings
from app.schemas import (
    FeedbackRequest,
    FieldActionStateRequest,
    FieldSeasonHistoryCreate,
    FieldStageUpdate,
    PushKeys,
    PushSubscribeRequest,
    RainLevel,
    SavedFieldCreate,
    Season,
    SoilTest,
    SoilType,
    WaterSource,
)
from app.services.catalyst_datastore import (
    CatalystDataStoreAdapter,
    CatalystDataStoreError,
    _escape_zcql,
)
from app.services.storage import SQLiteStorageAdapter, build_storage_adapter


class _FakeCatalystServer:
    """Tiny stateful mock matching Catalyst OAuth + /baas/v1/project/{id}/table & /zcql."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {}
        self._seq = 100
        self.token_calls = 0
        self.force_401_once = False
        self.last_queries: list[str] = []

    def _next_id(self) -> str:
        self._seq += 1
        return str(self._seq)

    def handle(self, req: httpx.Request) -> httpx.Response:
        if req.url.host.startswith("accounts.zoho."):
            self.token_calls += 1
            return httpx.Response(
                200,
                json={"access_token": f"tok_{self.token_calls}", "expires_in": 3600},
            )

        if self.force_401_once:
            self.force_401_once = False
            return httpx.Response(401, json={"status": "failure", "message": "expired"})

        assert req.headers.get("authorization", "").startswith("Zoho-oauthtoken ")
        assert req.headers.get("environment") in {"Development", "Production"}
        path = req.url.path

        if req.method == "POST" and path.endswith("/query"):
            query = json.loads(req.content.decode("utf-8"))["query"]
            self.last_queries.append(query)
            return httpx.Response(200, json={"status": "success", "data": self._exec_zcql(query)})

        m_row = re.search(r"/table/([^/]+)/row(?:/([^/]+))?$", path)
        if m_row:
            table, row_id = m_row.group(1), m_row.group(2)
            rows = self.tables.setdefault(table, [])
            if req.method == "POST":
                payload = json.loads(req.content.decode("utf-8"))
                inserted = []
                for item in payload:
                    rec = {"ROWID": self._next_id(), **item}
                    rows.append(rec)
                    inserted.append(rec)
                return httpx.Response(201, json={"status": "success", "data": inserted})
            if req.method == "PUT":
                payload = json.loads(req.content.decode("utf-8"))
                updated = []
                for item in payload:
                    rid = str(item["ROWID"])
                    for rec in rows:
                        if str(rec["ROWID"]) == rid:
                            rec.update(item)
                            updated.append(dict(rec))
                            break
                return httpx.Response(200, json={"status": "success", "data": updated})
            if req.method == "DELETE" and row_id:
                self.tables[table] = [r for r in rows if str(r["ROWID"]) != str(row_id)]
                return httpx.Response(200, json={"status": "success", "data": {"ROWID": row_id}})

        return httpx.Response(404, json={"status": "failure", "message": f"unhandled {req.method} {path}"})

    def _exec_zcql(self, query: str) -> list[dict[str, Any]]:
        m = re.match(
            r"SELECT\s+.+?\s+FROM\s+([a-z_]+)(?:\s+WHERE\s+(.+?))?"
            r"(?:\s+ORDER\s+BY\s+([a-z_]+)(?:\s+(ASC|DESC))?)?"
            r"(?:\s+LIMIT\s+(\d+))?$",
            query.strip(),
            re.IGNORECASE,
        )
        assert m, f"Unsupported mock ZCQL: {query}"
        table, where, order_col, order_dir, limit_s = m.groups()
        rows = list(self.tables.get(table, []))
        if where:
            for cond in re.split(r"\s+AND\s+", where, flags=re.IGNORECASE):
                mc_eq = re.match(r"([a-z_]+)\s*=\s*'((?:''|[^'])*)'$", cond.strip(), re.IGNORECASE)
                mc_num = re.match(r"([a-z_]+)\s*=\s*(-?\d+(?:\.\d+)?)$", cond.strip(), re.IGNORECASE)
                mc_le = re.match(r"([a-z_]+)\s*<=\s*(-?\d+(?:\.\d+)?)$", cond.strip(), re.IGNORECASE)
                if mc_eq:
                    col, val = mc_eq.group(1), mc_eq.group(2).replace("''", "'")
                    rows = [r for r in rows if str(r.get(col, "")) == val]
                elif mc_num:
                    col, val = mc_num.group(1), float(mc_num.group(2))
                    rows = [r for r in rows if float(r.get(col, -999999)) == val]
                elif mc_le:
                    col, val = mc_le.group(1), float(mc_le.group(2))
                    rows = [r for r in rows if float(r.get(col, 9999999999)) <= val]
        if order_col:
            reverse = (order_dir or "ASC").upper() == "DESC"
            rows.sort(key=lambda r: str(r.get(order_col, "")), reverse=reverse)
        if limit_s:
            rows = rows[: int(limit_s)]
        return [{table: dict(r)} for r in rows]


def _make_adapter(tmp_path: Path, server: _FakeCatalystServer, **overrides) -> CatalystDataStoreAdapter:
    base = {
        "DB_PATH": str(tmp_path / "unused.db"),
        "STORAGE_BACKEND": "catalyst_datastore",
        "PERSISTENT_STORE_VERIFIED": True,
        "DATASTORE_DC": "in",
        "DATASTORE_PROJECT_ID": "43505000001127001",
        "DATASTORE_ENVIRONMENT": "Development",
        "DATASTORE_CLIENT_ID": "fake-client-id",
        "DATASTORE_CLIENT_SECRET": "fake-client-secret-value",
        "DATASTORE_REFRESH_TOKEN": "fake-refresh-token-value",
    }
    base.update(overrides)
    return CatalystDataStoreAdapter(Settings(**base), transport=httpx.MockTransport(server.handle))


def test_build_storage_adapter_selection_and_safe_fallback(tmp_path: Path) -> None:
    cfg_missing = Settings(
        DB_PATH=str(tmp_path / "f1.db"),
        STORAGE_BACKEND="catalyst_datastore",
        PERSISTENT_STORE_VERIFIED=True,
    )
    assert isinstance(build_storage_adapter(cfg_missing), SQLiteStorageAdapter)

    cfg_unverified = Settings(
        DB_PATH=str(tmp_path / "f2.db"),
        STORAGE_BACKEND="catalyst_datastore",
        PERSISTENT_STORE_VERIFIED=False,
        DATASTORE_PROJECT_ID="123",
        DATASTORE_CLIENT_ID="cid",
        DATASTORE_CLIENT_SECRET="sec",
        DATASTORE_REFRESH_TOKEN="ref",
    )
    assert isinstance(build_storage_adapter(cfg_unverified), SQLiteStorageAdapter)

    cfg_ok = Settings(
        DB_PATH=str(tmp_path / "f3.db"),
        STORAGE_BACKEND="catalyst_datastore",
        PERSISTENT_STORE_VERIFIED=True,
        DATASTORE_PROJECT_ID="123",
        DATASTORE_CLIENT_ID="cid",
        DATASTORE_CLIENT_SECRET="sec",
        DATASTORE_REFRESH_TOKEN="ref",
    )
    adapter = build_storage_adapter(cfg_ok)
    assert isinstance(adapter, CatalystDataStoreAdapter)
    assert adapter.persistence_status()["persistent_verified"] is True


def test_catalyst_datastore_full_crud_and_oauth_retry(tmp_path: Path) -> None:
    srv = _FakeCatalystServer()
    ad = _make_adapter(tmp_path, srv)

    # Connectivity probe + OAuth token cached across calls
    assert ad.check_ready() == (True, "catalyst_datastore_ok")
    assert srv.token_calls == 1

    # Saved fields + stage update
    f = ad.save_field(
        SavedFieldCreate(
            anonymous_id="anon_123456",
            field_label="Plot A",
            soil=SoilType.BLACK,
            season=Season.KHARIF,
            rain=RainLevel.MEDIUM,
            water=WaterSource.RAINFED,
            crop_id="jowar",
            lat=12.9716,
            lon=77.5946,
            sowing_date="2026-06-15",
            soil_test=SoilTest(n=210, p=18, k=160, ph=6.8),
        )
    )
    assert ad.get_field(f.id) is not None
    assert len(ad.list_fields("anon_123456")) == 1
    srv.force_401_once = True  # Must auto-refresh token once on 401
    updated = ad.update_field_stage(f.id, FieldStageUpdate(stage_override="flowering"))
    assert updated is not None and updated.stage_override == "flowering"
    assert srv.token_calls == 2

    # Action states (upsert insert -> update)
    ad.upsert_action_state(f.id, FieldActionStateRequest(action_key="irrigate", status="snoozed"))
    ad.upsert_action_state(f.id, FieldActionStateRequest(action_key="irrigate", status="done"))
    states = ad.list_action_states(f.id)
    assert len(states) == 1 and states[0].status == "done"

    # Season history
    ad.record_field_history(
        f.id,
        FieldSeasonHistoryCreate(
            anonymous_id="anon_123456",
            crop_id="jowar",
            season=Season.KHARIF,
            outcome_rating="good",
            notes_short="Good yield",
        ),
    )
    assert len(ad.list_field_history(f.id)) == 1

    # Push subscriptions
    sub = PushSubscribeRequest(
        anonymous_id="anon_123456",
        endpoint="https://push.example/ep1",
        keys=PushKeys(p256dh="pk_1234567890", auth="auth_123456"),
        lat=12.97,
        lon=77.59,
        crop_id="jowar",
        season=Season.KHARIF,
        lang="kn",
    )
    sid = ad.upsert_push_subscription(sub)
    assert sid.startswith("sub_")
    assert len(ad.list_push_subscriptions()) == 1
    assert ad.delete_push_subscription("https://push.example/ep1") is True
    assert ad.list_push_subscriptions() == []

    # Feedback + stats + export
    ad.record_feedback(
        FeedbackRequest(anonymous_id="anon_123456", rating=5, helpful=True, crop_id="jowar", lang="kn")
    )
    stats = ad.get_aggregate_stats()
    assert stats.total_feedback == 1 and stats.helpful_count == 1 and stats.average_rating == 5.0
    exp = ad.export_all()
    assert len(exp["saved_fields"]) == 1 and len(exp["feedback"]) == 1

    # Archive cache
    ad.set_archive_cache("k1", '{"ok":true}', "2026-12-21T00:00:00Z")
    hit = ad.get_archive_cache("k1", max_age_s=60.0)
    assert hit is not None and hit[0] == '{"ok":true}'

    # WhatsApp idempotency, session, opt-out, monthly cap notice-once
    assert ad.claim_whatsapp_message("twilio:SM1", ttl_hours=24) is True
    assert ad.claim_whatsapp_message("twilio:SM1", ttl_hours=24) is False
    ad.upsert_whatsapp_session(
        "hash_1",
        locale="kn",
        opted_in=True,
        opted_out=False,
        step="menu",
        answers={"soil": "black"},
        ttl_minutes=60,
    )
    sess = ad.get_whatsapp_session("hash_1")
    assert sess is not None and sess["locale"] == "kn"
    assert ad.delete_whatsapp_session("hash_1") is True
    assert ad.reserve_whatsapp_outbound("2026-12", cap=1) == (True, False, 1)
    assert ad.reserve_whatsapp_outbound("2026-12", cap=1) == (False, True, 1)
    assert ad.reserve_whatsapp_outbound("2026-12", cap=1) == (False, False, 1)
    assert ad.get_whatsapp_outbound_usage("2026-12")["count"] == 1

    # Expert review decision + audit + signoff
    ad.record_review_decision(
        item_id="i1",
        file_name="crops.json",
        json_path="$.crops[0]",
        action="approve",
        status="approved",
        before_state={"status": "pending"},
        proposed_value=None,
        reviewer_name="Dr. Rao",
        institution="UAS Bengaluru",
        notes="Verified",
    )
    assert "i1" in ad.list_review_decisions()
    assert len(ad.list_review_audit_log()) == 1
    ad.record_review_signoff(reviewer_name="Dr. Rao", institution="UAS Bengaluru", rules_version="2026.12.0")
    assert ad.get_latest_review_signoff()["institution"] == "UAS Bengaluru"


def test_zcql_escaping_and_secret_redaction(tmp_path: Path) -> None:
    assert _escape_zcql("o'reilly\x00\\x") == "o''reilly\\\\x"

    def _fail_oauth(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="bad secret fake-client-secret-value")

    srv = _FakeCatalystServer()
    ad = _make_adapter(tmp_path, srv)
    ad._transport = httpx.MockTransport(_fail_oauth)
    with pytest.raises(CatalystDataStoreError) as exc_info:
        ad._get_access_token(force_refresh=True)
    assert "fake-client-secret-value" not in str(exc_info.value)

    def _http200_error(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"error": "invalid_code", "hint": "fake-refresh-token-value"})

    ad._transport = httpx.MockTransport(_http200_error)
    with pytest.raises(CatalystDataStoreError) as exc_info2:
        ad._get_access_token(force_refresh=True)
    assert "error=invalid_code" in str(exc_info2.value)
    assert "fake-refresh-token-value" not in str(exc_info2.value)
