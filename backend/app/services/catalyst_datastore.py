"""Zoho Catalyst Data Store REST + ZCQL adapter implementing StorageAdapter.

Supports all Advisior non-PII tables using OAuth 2.0 refresh-token auth and strict
per-request timeouts. Zero secrets are ever logged or echoed in errors.
See docs/CATALYST_DATASTORE.md for the exact table schemas to create in Catalyst Console.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx

from app.config import Settings
from app.providers.base import redact_secrets
from app.schemas import (
    FeedbackRequest,
    FieldActionStateOut,
    FieldActionStateRequest,
    FieldSeasonHistoryCreate,
    FieldSeasonHistoryOut,
    FieldStageUpdate,
    PushSubscribeRequest,
    SavedFieldCreate,
    SavedFieldOut,
    Season,
    SoilTest,
    StatsResponse,
)
from app.services.storage import StorageAdapter

logger = logging.getLogger("advisior.storage.catalyst")

_DC_HOSTS: dict[str, tuple[str, str]] = {
    "in": ("https://accounts.zoho.in", "https://api.catalyst.zoho.in"),
    "us": ("https://accounts.zoho.com", "https://api.catalyst.zoho.com"),
    "eu": ("https://accounts.zoho.eu", "https://api.catalyst.zoho.eu"),
    "au": ("https://accounts.zoho.com.au", "https://api.catalyst.zoho.com.au"),
}

REQUIRED_CATALYST_TABLES: tuple[str, ...] = (
    "saved_fields",
    "field_action_states",
    "field_season_history",
    "push_subscriptions",
    "feedback",
    "insights_archive_cache",
    "whatsapp_sessions",
    "whatsapp_seen_messages",
    "whatsapp_outbound_usage",
    "expert_review_items",
    "expert_review_audit",
    "expert_review_signoff",
)


def _escape_zcql(val: str) -> str:
    """Safely escape string literals for ZCQL single-quoted values."""
    cleaned = val.replace("\x00", "")
    return cleaned.replace("\\", "\\\\").replace("'", "''")


def _extract_row_dict(item: dict[str, Any], table: str) -> dict[str, Any]:
    """Unwrap ZCQL responses ({table: {...}}) or plain Data Store row dicts."""
    if table in item and isinstance(item[table], dict):
        return item[table]
    return item


def _to_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    return str(val).strip().lower() in {"1", "true", "yes"}


def _to_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _to_int(val: Any, default: int = 0) -> int:
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


class CatalystDataStoreError(RuntimeError):
    """Secret-redacted error raised when a Catalyst Data Store request fails."""


class CatalystDataStoreAdapter(StorageAdapter):
    """Persistent storage adapter backed by Zoho Catalyst Data Store REST APIs + ZCQL."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.dc = settings.DATASTORE_DC
        accounts_base, api_base = _DC_HOSTS.get(self.dc, _DC_HOSTS["in"])
        self.accounts_url = f"{accounts_base}/oauth/v2/token"
        self.project_id = settings.DATASTORE_PROJECT_ID.strip()
        self.environment = settings.DATASTORE_ENVIRONMENT
        self.api_base = f"{api_base}/baas/v1/project/{self.project_id}"
        self.client_id = settings.DATASTORE_CLIENT_ID.strip()
        self.client_secret = settings.DATASTORE_CLIENT_SECRET.strip()
        self.refresh_token = settings.DATASTORE_REFRESH_TOKEN.strip()
        self.timeout_s = float(settings.DATASTORE_TIMEOUT_SECONDS)
        self._secrets = settings.secret_values()
        self._transport = transport
        self._token_lock = threading.Lock()
        self._access_token: str = ""
        self._token_expires_at: float = 0.0

    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=self.timeout_s, transport=self._transport)

    def _get_access_token(self, *, force_refresh: bool = False) -> str:
        with self._token_lock:
            now = time.monotonic()
            if not force_refresh and self._access_token and now < self._token_expires_at:
                return self._access_token
            if not (self.client_id and self.client_secret and self.refresh_token):
                raise CatalystDataStoreError("Catalyst OAuth credentials are incomplete.")
            try:
                with self._client() as client:
                    resp = client.post(
                        self.accounts_url,
                        data={
                            "refresh_token": self.refresh_token,
                            "client_id": self.client_id,
                            "client_secret": self.client_secret,
                            "grant_type": "refresh_token",
                        },
                    )
            except httpx.RequestError as exc:
                raise CatalystDataStoreError(
                    redact_secrets(f"Catalyst OAuth request failed: {type(exc).__name__}", self._secrets)
                ) from exc
            if resp.status_code >= 400:
                raise CatalystDataStoreError(
                    redact_secrets(f"Catalyst OAuth failed with HTTP {resp.status_code}.", self._secrets)
                )
            try:
                payload = resp.json()
            except ValueError as exc:
                raise CatalystDataStoreError("Catalyst OAuth returned invalid JSON.") from exc
            token = str(payload.get("access_token") or "").strip()
            if not token:
                raw_err = str(payload.get("error") or "").strip()[:80]
                if raw_err:
                    raise CatalystDataStoreError(
                        redact_secrets(
                            f"Catalyst OAuth response missing access_token (error={raw_err}).",
                            self._secrets,
                        )
                    )
                raise CatalystDataStoreError("Catalyst OAuth response missing access_token.")
            expires_in = max(60, _to_int(payload.get("expires_in"), 3600))
            self._access_token = token
            self._token_expires_at = now + max(30, expires_in - 60)
            return token

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any | None = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        url = f"{self.api_base}{path}"
        for attempt in range(2):
            token = self._get_access_token(force_refresh=(attempt == 1))
            headers = {
                "Authorization": f"Zoho-oauthtoken {token}",
                "Environment": self.environment,
                "Content-Type": "application/json",
            }
            try:
                with self._client() as client:
                    resp = client.request(method, url, headers=headers, json=json_body, params=params)
            except httpx.RequestError as exc:
                raise CatalystDataStoreError(
                    redact_secrets(f"Catalyst Data Store request error: {type(exc).__name__}", self._secrets)
                ) from exc
            if resp.status_code == 401 and attempt == 0:
                continue
            if resp.status_code >= 400:
                detail = ""
                try:
                    err_body = resp.json()
                    if isinstance(err_body, dict):
                        raw_data = err_body.get("data")
                        err_data = raw_data if isinstance(raw_data, dict) else err_body
                        code = str(err_data.get("error_code") or "").strip()[:40]
                        msg = str(err_data.get("message") or "").strip()[:120]
                        parts = [p for p in (code, msg) if p]
                        if parts:
                            detail = f" ({' - '.join(parts)})"
                except ValueError:
                    detail = ""
                raise CatalystDataStoreError(
                    redact_secrets(
                        f"Catalyst Data Store {method} {path} failed: HTTP {resp.status_code}{detail}",
                        self._secrets,
                    )
                )
            if resp.status_code == 204 or not resp.content:
                return {}
            try:
                body = resp.json()
            except ValueError as exc:
                raise CatalystDataStoreError("Catalyst Data Store returned invalid JSON.") from exc
            return body.get("data", body) if isinstance(body, dict) else body
        raise CatalystDataStoreError("Catalyst Data Store authentication failed after token refresh.")

    def _zcql(self, query: str) -> list[dict[str, Any]]:
        data = self._request("POST", "/query", json_body={"query": query})
        return data if isinstance(data, list) else []

    def _insert_row(self, table: str, row: dict[str, Any]) -> dict[str, Any]:
        data = self._request("POST", f"/table/{table}/row", json_body=[row])
        if isinstance(data, list) and data and isinstance(data[0], dict):
            return data[0]
        if isinstance(data, dict):
            return data
        return row

    def _update_row(self, table: str, row_id: str | int, updates: dict[str, Any]) -> dict[str, Any]:
        payload = {"ROWID": str(row_id), **updates}
        data = self._request("PUT", f"/table/{table}/row", json_body=[payload])
        if isinstance(data, list) and data and isinstance(data[0], dict):
            return data[0]
        return payload

    def _delete_row(self, table: str, row_id: str | int) -> bool:
        self._request("DELETE", f"/table/{table}/row/{row_id}")
        return True

    def check_ready(self) -> tuple[bool, str]:
        """Lightweight connectivity probe against Catalyst Data Store (no PII read)."""
        try:
            self._zcql("SELECT ROWID FROM feedback LIMIT 1")
            return True, "catalyst_datastore_ok"
        except CatalystDataStoreError as exc:
            return False, redact_secrets(str(exc), self._secrets)

    def persistence_status(self) -> dict[str, Any]:
        verified = bool(self.settings.PERSISTENT_STORE_VERIFIED)
        return {
            "backend": "catalyst_datastore",
            "persistent_verified": verified,
            "data_loss_risk": not verified,
            "detail": (
                f"Zoho Catalyst Data Store ({self.dc}, env={self.environment}) verified."
                if verified
                else (
                    "Catalyst Data Store adapter configured but PERSISTENT_STORE_VERIFIED=false. "
                    "Run scripts/verify_catalyst_datastore.py before enabling Production writes."
                )
            ),
        }

    @staticmethod
    def _row_to_saved_field(row: dict[str, Any]) -> SavedFieldOut:
        soil_test = None
        raw_st = row.get("soil_test_json")
        if raw_st:
            try:
                soil_test = SoilTest.model_validate_json(str(raw_st))
            except Exception:  # noqa: BLE001
                soil_test = None
        return SavedFieldOut(
            id=str(row.get("field_id") or row.get("id") or ""),
            anonymous_id=str(row.get("anonymous_id") or ""),
            field_label=str(row.get("field_label") or ""),
            soil=str(row.get("soil") or "black"),  # type: ignore[arg-type]
            season=Season(str(row.get("season") or "kharif")),
            rain=str(row.get("rain") or "medium"),  # type: ignore[arg-type]
            water=str(row.get("water") or "rainfed"),  # type: ignore[arg-type]
            crop_id=str(row.get("crop_id") or ""),
            lat_round=_to_float(row.get("lat_round")),
            lon_round=_to_float(row.get("lon_round")),
            sowing_date=str(row["sowing_date"]) if row.get("sowing_date") else None,
            stage_override=str(row["stage_override"]) if row.get("stage_override") else None,
            soil_test=soil_test,
            created_at=str(row.get("created_at") or ""),
        )

    def save_field(self, payload: SavedFieldCreate) -> SavedFieldOut:
        fid = f"fld_{uuid.uuid4().hex[:12]}"
        created = datetime.now(UTC).isoformat()
        lat_r = round(payload.lat, 2)
        lon_r = round(payload.lon, 2)
        row = {
            "field_id": fid,
            "anonymous_id": payload.anonymous_id,
            "field_label": payload.field_label,
            "soil": payload.soil.value,
            "season": payload.season.value,
            "rain": payload.rain.value,
            "water": payload.water.value,
            "crop_id": payload.crop_id,
            "lat_round": lat_r,
            "lon_round": lon_r,
            "sowing_date": payload.sowing_date or "",
            "stage_override": payload.stage_override or "",
            "soil_test_json": payload.soil_test.model_dump_json() if payload.soil_test else "",
            "created_at": created,
        }
        self._insert_row("saved_fields", row)
        return SavedFieldOut(
            id=fid,
            anonymous_id=payload.anonymous_id,
            field_label=payload.field_label,
            soil=payload.soil,
            season=payload.season,
            rain=payload.rain,
            water=payload.water,
            crop_id=payload.crop_id,
            lat_round=lat_r,
            lon_round=lon_r,
            sowing_date=payload.sowing_date,
            stage_override=payload.stage_override,
            soil_test=payload.soil_test,
            created_at=created,
        )

    def list_fields(self, anonymous_id: str) -> list[SavedFieldOut]:
        aid = _escape_zcql(anonymous_id)
        rows = self._zcql(
            f"SELECT * FROM saved_fields WHERE anonymous_id = '{aid}' ORDER BY created_at DESC LIMIT 50"
        )
        return [self._row_to_saved_field(_extract_row_dict(r, "saved_fields")) for r in rows]

    def _find_field_row(self, field_id: str) -> dict[str, Any] | None:
        fid = _escape_zcql(field_id)
        rows = self._zcql(f"SELECT * FROM saved_fields WHERE field_id = '{fid}' LIMIT 1")
        return _extract_row_dict(rows[0], "saved_fields") if rows else None

    def get_field(self, field_id: str) -> SavedFieldOut | None:
        row = self._find_field_row(field_id)
        return self._row_to_saved_field(row) if row else None

    def update_field_stage(self, field_id: str, payload: FieldStageUpdate) -> SavedFieldOut | None:
        row = self._find_field_row(field_id)
        if row is None or not row.get("ROWID"):
            return None
        existing = self._row_to_saved_field(row)
        new_override = (
            payload.stage_override
            if "stage_override" in payload.model_fields_set
            else existing.stage_override
        )
        new_sowing = (
            payload.sowing_date if "sowing_date" in payload.model_fields_set else existing.sowing_date
        )
        self._update_row(
            "saved_fields",
            row["ROWID"],
            {"stage_override": new_override or "", "sowing_date": new_sowing or ""},
        )
        return self.get_field(field_id)

    def upsert_action_state(self, field_id: str, payload: FieldActionStateRequest) -> FieldActionStateOut:
        updated = datetime.now(UTC).isoformat()
        fid = _escape_zcql(field_id)
        ak = _escape_zcql(payload.action_key)
        rows = self._zcql(
            f"SELECT ROWID FROM field_action_states WHERE field_id = '{fid}' AND action_key = '{ak}' LIMIT 1"
        )
        data = {
            "field_id": field_id,
            "action_key": payload.action_key,
            "status": payload.status,
            "snooze_until": payload.snooze_until or "",
            "updated_at": updated,
        }
        if rows:
            rid = _extract_row_dict(rows[0], "field_action_states").get("ROWID")
            self._update_row("field_action_states", str(rid), data)
        else:
            self._insert_row("field_action_states", data)
        return FieldActionStateOut(
            field_id=field_id,
            action_key=payload.action_key,
            status=payload.status,
            snooze_until=payload.snooze_until,
            updated_at=updated,
        )

    def list_action_states(self, field_id: str) -> list[FieldActionStateOut]:
        fid = _escape_zcql(field_id)
        rows = self._zcql(f"SELECT * FROM field_action_states WHERE field_id = '{fid}' LIMIT 100")
        out: list[FieldActionStateOut] = []
        for item in rows:
            r = _extract_row_dict(item, "field_action_states")
            out.append(
                FieldActionStateOut(
                    field_id=str(r.get("field_id") or field_id),
                    action_key=str(r.get("action_key") or ""),
                    status=str(r.get("status") or "done"),  # type: ignore[arg-type]
                    snooze_until=str(r["snooze_until"]) if r.get("snooze_until") else None,
                    updated_at=str(r.get("updated_at") or ""),
                )
            )
        return out

    def record_field_history(self, field_id: str, payload: FieldSeasonHistoryCreate) -> FieldSeasonHistoryOut:
        hid = f"hist_{uuid.uuid4().hex[:12]}"
        created = datetime.now(UTC).isoformat()
        notes = payload.notes_short.strip()
        self._insert_row(
            "field_season_history",
            {
                "history_id": hid,
                "field_id": field_id,
                "anonymous_id": payload.anonymous_id,
                "crop_id": payload.crop_id,
                "season": payload.season.value,
                "sowing_date": payload.sowing_date or "",
                "harvest_date": payload.harvest_date or "",
                "outcome_rating": payload.outcome_rating,
                "notes_short": notes,
                "created_at": created,
            },
        )
        return FieldSeasonHistoryOut(
            id=hid,
            field_id=field_id,
            anonymous_id=payload.anonymous_id,
            crop_id=payload.crop_id,
            season=payload.season,
            sowing_date=payload.sowing_date,
            harvest_date=payload.harvest_date,
            outcome_rating=payload.outcome_rating,
            notes_short=notes,
            created_at=created,
        )

    def list_field_history(self, field_id: str) -> list[FieldSeasonHistoryOut]:
        fid = _escape_zcql(field_id)
        rows = self._zcql(
            f"SELECT * FROM field_season_history WHERE field_id = '{fid}' ORDER BY created_at DESC LIMIT 20"
        )
        out: list[FieldSeasonHistoryOut] = []
        for item in rows:
            r = _extract_row_dict(item, "field_season_history")
            out.append(
                FieldSeasonHistoryOut(
                    id=str(r.get("history_id") or r.get("id") or ""),
                    field_id=str(r.get("field_id") or field_id),
                    anonymous_id=str(r.get("anonymous_id") or ""),
                    crop_id=str(r.get("crop_id") or ""),
                    season=Season(str(r.get("season") or "kharif")),
                    sowing_date=str(r["sowing_date"]) if r.get("sowing_date") else None,
                    harvest_date=str(r["harvest_date"]) if r.get("harvest_date") else None,
                    outcome_rating=str(r.get("outcome_rating") or "average"),  # type: ignore[arg-type]
                    notes_short=str(r.get("notes_short") or ""),
                    created_at=str(r.get("created_at") or ""),
                )
            )
        return out

    def upsert_push_subscription(self, sub: PushSubscribeRequest) -> str:
        sid = f"sub_{uuid.uuid4().hex[:12]}"
        created = datetime.now(UTC).isoformat()
        ep = _escape_zcql(sub.endpoint)
        rows = self._zcql(f"SELECT ROWID, sub_id FROM push_subscriptions WHERE endpoint = '{ep}' LIMIT 1")
        data = {
            "anonymous_id": sub.anonymous_id,
            "endpoint": sub.endpoint,
            "p256dh": sub.keys.p256dh,
            "auth": sub.keys.auth,
            "lat_round": round(sub.lat, 2),
            "lon_round": round(sub.lon, 2),
            "crop_id": sub.crop_id or "",
            "season": sub.season.value,
            "lang": sub.lang,
            "created_at": created,
        }
        if rows:
            r = _extract_row_dict(rows[0], "push_subscriptions")
            sid = str(r.get("sub_id") or sid)
            self._update_row("push_subscriptions", str(r["ROWID"]), data)
        else:
            data["sub_id"] = sid
            self._insert_row("push_subscriptions", data)
        return sid

    def delete_push_subscription(self, endpoint: str) -> bool:
        ep = _escape_zcql(endpoint)
        rows = self._zcql(f"SELECT ROWID FROM push_subscriptions WHERE endpoint = '{ep}' LIMIT 1")
        if not rows:
            return False
        rid = _extract_row_dict(rows[0], "push_subscriptions").get("ROWID")
        return self._delete_row("push_subscriptions", str(rid)) if rid else False

    def list_push_subscriptions(self) -> list[dict[str, Any]]:
        rows = self._zcql("SELECT * FROM push_subscriptions ORDER BY created_at DESC LIMIT 200")
        return [_extract_row_dict(r, "push_subscriptions") for r in rows]

    def record_feedback(self, fb: FeedbackRequest) -> tuple[str, str]:
        fid = f"fb_{uuid.uuid4().hex[:12]}"
        created = datetime.now(UTC).isoformat()
        self._insert_row(
            "feedback",
            {
                "feedback_id": fid,
                "anonymous_id": fb.anonymous_id,
                "rating": int(fb.rating),
                "helpful": 1 if fb.helpful else 0,
                "crop_id": fb.crop_id or "",
                "lang": fb.lang,
                "category": fb.category,
                "created_at": created,
            },
        )
        return fid, created

    def get_aggregate_stats(self) -> StatsResponse:
        pstatus = self.persistence_status()
        fb_rows = [
            _extract_row_dict(r, "feedback")
            for r in self._zcql("SELECT rating, helpful, lang FROM feedback LIMIT 300")
        ]
        fld_rows = [
            _extract_row_dict(r, "saved_fields")
            for r in self._zcql("SELECT crop_id FROM saved_fields LIMIT 300")
        ]
        sub_rows = self._zcql("SELECT ROWID FROM push_subscriptions LIMIT 300")

        total_fb = len(fb_rows)
        helpful_cnt = sum(1 for r in fb_rows if _to_bool(r.get("helpful")))
        ratings = [_to_float(r.get("rating")) for r in fb_rows if r.get("rating") is not None]
        avg_r = round(sum(ratings) / len(ratings), 2) if ratings else None
        by_lang: dict[str, int] = {}
        for r in fb_rows:
            loc = str(r.get("lang") or "en")
            by_lang[loc] = by_lang.get(loc, 0) + 1
        crop_counts: dict[str, int] = {}
        for r in fld_rows:
            cid = str(r.get("crop_id") or "")
            if cid:
                crop_counts[cid] = crop_counts.get(cid, 0) + 1
        top_crops = [
            {"crop_id": k, "count": v}
            for k, v in sorted(crop_counts.items(), key=lambda kv: kv[1], reverse=True)[:5]
        ]
        return StatsResponse(
            persistence_backend=str(pstatus["backend"]),
            persistent_store_verified=bool(pstatus["persistent_verified"]),
            data_loss_risk=bool(pstatus["data_loss_risk"]),
            total_feedback=total_fb,
            helpful_count=helpful_cnt,
            average_rating=avg_r,
            saved_fields_count=len(fld_rows),
            push_subscriptions_count=len(sub_rows),
            feedback_by_lang=by_lang,
            top_crops=top_crops,
        )

    def export_all(self) -> dict[str, Any]:
        fields = [
            _extract_row_dict(r, "saved_fields") for r in self._zcql("SELECT * FROM saved_fields LIMIT 300")
        ]
        feedback = [_extract_row_dict(r, "feedback") for r in self._zcql("SELECT * FROM feedback LIMIT 300")]
        subs_raw = self.list_push_subscriptions()
        subs = [
            {
                "id": str(r.get("sub_id") or r.get("ROWID") or ""),
                "anonymous_id": str(r.get("anonymous_id") or ""),
                "lat_round": r.get("lat_round"),
                "lon_round": r.get("lon_round"),
                "crop_id": r.get("crop_id"),
                "season": r.get("season"),
                "lang": r.get("lang"),
                "created_at": r.get("created_at"),
            }
            for r in subs_raw
        ]
        return {
            "exported_at": datetime.now(UTC).isoformat(),
            "persistence": self.persistence_status(),
            "stats": self.get_aggregate_stats().model_dump(),
            "saved_fields": fields,
            "push_subscriptions_redacted": subs,
            "feedback": feedback,
        }

    # --- Archive / NDVI cache ---
    def get_archive_cache(self, cache_key: str, max_age_s: float) -> tuple[str, str, float] | None:
        ck = _escape_zcql(cache_key)
        rows = self._zcql(
            f"SELECT payload_json, fetched_at, created_epoch FROM insights_archive_cache "
            f"WHERE cache_key = '{ck}' LIMIT 1"
        )
        if not rows:
            return None
        r = _extract_row_dict(rows[0], "insights_archive_cache")
        age = max(0.0, time.time() - _to_float(r.get("created_epoch")))
        if age > max_age_s:
            return None
        return str(r.get("payload_json") or ""), str(r.get("fetched_at") or ""), round(age, 2)

    def set_archive_cache(self, cache_key: str, payload_json: str, fetched_at: str) -> None:
        ck = _escape_zcql(cache_key)
        rows = self._zcql(f"SELECT ROWID FROM insights_archive_cache WHERE cache_key = '{ck}' LIMIT 1")
        data = {
            "cache_key": cache_key,
            "payload_json": payload_json,
            "fetched_at": fetched_at,
            "created_epoch": time.time(),
        }
        if rows:
            rid = _extract_row_dict(rows[0], "insights_archive_cache").get("ROWID")
            self._update_row("insights_archive_cache", str(rid), data)
        else:
            self._insert_row("insights_archive_cache", data)

    # --- WhatsApp persistent state (zero raw phones, text, or audio) ---
    def prune_expired_whatsapp_state(self, now_epoch: float | None = None) -> tuple[int, int]:
        now = time.time() if now_epoch is None else now_epoch
        s_deleted = 0
        m_deleted = 0
        s_rows = self._zcql(
            f"SELECT ROWID FROM whatsapp_sessions WHERE expires_at_epoch <= {now} AND opted_out = 0 LIMIT 50"
        )
        for item in s_rows:
            rid = _extract_row_dict(item, "whatsapp_sessions").get("ROWID")
            if rid and self._delete_row("whatsapp_sessions", str(rid)):
                s_deleted += 1
        m_rows = self._zcql(
            f"SELECT ROWID FROM whatsapp_seen_messages WHERE expires_at_epoch <= {now} LIMIT 50"
        )
        for item in m_rows:
            rid = _extract_row_dict(item, "whatsapp_seen_messages").get("ROWID")
            if rid and self._delete_row("whatsapp_seen_messages", str(rid)):
                m_deleted += 1
        return s_deleted, m_deleted

    def claim_whatsapp_message(self, message_key: str, *, ttl_hours: int) -> bool:
        now = time.time()
        mk = _escape_zcql(message_key)
        existing = self._zcql(f"SELECT ROWID FROM whatsapp_seen_messages WHERE message_key = '{mk}' LIMIT 1")
        if existing:
            return False
        self._insert_row(
            "whatsapp_seen_messages",
            {
                "message_key": message_key,
                "expires_at_epoch": now + max(1, ttl_hours) * 3600.0,
                "created_at": datetime.now(UTC).isoformat(),
            },
        )
        return True

    def get_whatsapp_session(self, phone_hash: str) -> dict[str, Any] | None:
        now = time.time()
        ph = _escape_zcql(phone_hash)
        rows = self._zcql(f"SELECT * FROM whatsapp_sessions WHERE phone_hash = '{ph}' LIMIT 1")
        if not rows:
            return None
        r = _extract_row_dict(rows[0], "whatsapp_sessions")
        opted_out = _to_bool(r.get("opted_out"))
        exp = _to_float(r.get("expires_at_epoch"))
        if not opted_out and exp <= now:
            if r.get("ROWID"):
                self._delete_row("whatsapp_sessions", str(r["ROWID"]))
            return None
        try:
            answers = json.loads(str(r.get("answers_json") or "{}"))
            if not isinstance(answers, dict):
                answers = {}
        except ValueError:
            answers = {}
        return {
            "phone_hash": str(r.get("phone_hash") or phone_hash),
            "locale": str(r["locale"]) if r.get("locale") else None,
            "opted_in": _to_bool(r.get("opted_in")),
            "opted_out": opted_out,
            "step": str(r.get("step") or "welcome"),
            "answers": answers,
            "expires_at_epoch": exp,
            "updated_at": str(r.get("updated_at") or ""),
        }

    def upsert_whatsapp_session(
        self,
        phone_hash: str,
        *,
        locale: str | None,
        opted_in: bool,
        opted_out: bool,
        step: str,
        answers: dict[str, Any],
        ttl_minutes: int,
    ) -> None:
        now = time.time()
        ph = _escape_zcql(phone_hash)
        rows = self._zcql(f"SELECT ROWID FROM whatsapp_sessions WHERE phone_hash = '{ph}' LIMIT 1")
        data = {
            "phone_hash": phone_hash,
            "locale": locale or "",
            "opted_in": 1 if opted_in else 0,
            "opted_out": 1 if opted_out else 0,
            "step": step,
            "answers_json": json.dumps(answers, ensure_ascii=False),
            "expires_at_epoch": now + max(5, ttl_minutes) * 60.0,
            "updated_at": datetime.now(UTC).isoformat(),
        }
        if rows:
            rid = _extract_row_dict(rows[0], "whatsapp_sessions").get("ROWID")
            self._update_row("whatsapp_sessions", str(rid), data)
        else:
            self._insert_row("whatsapp_sessions", data)

    def delete_whatsapp_session(self, phone_hash: str) -> bool:
        ph = _escape_zcql(phone_hash)
        rows = self._zcql(f"SELECT ROWID FROM whatsapp_sessions WHERE phone_hash = '{ph}' LIMIT 1")
        if not rows:
            return False
        rid = _extract_row_dict(rows[0], "whatsapp_sessions").get("ROWID")
        return self._delete_row("whatsapp_sessions", str(rid)) if rid else False

    def reserve_whatsapp_outbound(self, month_key: str, *, cap: int) -> tuple[bool, bool, int]:
        now_iso = datetime.now(UTC).isoformat()
        mk = _escape_zcql(month_key)
        rows = self._zcql(
            f"SELECT ROWID, count, cap_notified FROM whatsapp_outbound_usage WHERE month_key = '{mk}' LIMIT 1"
        )
        if not rows:
            if cap <= 0:
                self._insert_row(
                    "whatsapp_outbound_usage",
                    {"month_key": month_key, "count": 0, "cap_notified": 1, "updated_at": now_iso},
                )
                return False, True, 0
            self._insert_row(
                "whatsapp_outbound_usage",
                {"month_key": month_key, "count": 1, "cap_notified": 0, "updated_at": now_iso},
            )
            return True, False, 1
        r = _extract_row_dict(rows[0], "whatsapp_outbound_usage")
        rid = str(r["ROWID"])
        cur_count = _to_int(r.get("count"))
        notified = _to_bool(r.get("cap_notified"))
        if cur_count >= cap:
            if not notified:
                self._update_row("whatsapp_outbound_usage", rid, {"cap_notified": 1, "updated_at": now_iso})
                return False, True, cur_count
            return False, False, cur_count
        new_count = cur_count + 1
        self._update_row("whatsapp_outbound_usage", rid, {"count": new_count, "updated_at": now_iso})
        return True, False, new_count

    def get_whatsapp_outbound_usage(self, month_key: str) -> dict[str, Any]:
        mk = _escape_zcql(month_key)
        rows = self._zcql(
            f"SELECT count, cap_notified, updated_at FROM whatsapp_outbound_usage "
            f"WHERE month_key = '{mk}' LIMIT 1"
        )
        if not rows:
            return {"month": month_key, "count": 0, "cap_notified": False, "updated_at": None}
        r = _extract_row_dict(rows[0], "whatsapp_outbound_usage")
        return {
            "month": month_key,
            "count": _to_int(r.get("count")),
            "cap_notified": _to_bool(r.get("cap_notified")),
            "updated_at": str(r.get("updated_at") or ""),
        }

    # --- Expert Review Console persistence ---
    def list_review_decisions(self) -> dict[str, dict[str, Any]]:
        rows = self._zcql("SELECT * FROM expert_review_items LIMIT 300")
        out: dict[str, dict[str, Any]] = {}
        for item in rows:
            r = _extract_row_dict(item, "expert_review_items")
            raw_prop = r.get("proposed_value_json")
            prop = json.loads(str(raw_prop)) if raw_prop else None
            iid = str(r.get("item_id") or "")
            out[iid] = {
                "item_id": iid,
                "file": str(r.get("file_name") or ""),
                "json_path": str(r.get("json_path") or ""),
                "status": str(r.get("status") or "pending"),
                "proposed_value": prop,
                "reviewer_name": str(r.get("reviewer_name") or ""),
                "institution": str(r.get("institution") or ""),
                "notes": str(r.get("notes") or ""),
                "updated_at": str(r.get("updated_at") or ""),
            }
        return out

    def record_review_decision(
        self,
        *,
        item_id: str,
        file_name: str,
        json_path: str,
        action: str,
        status: str,
        before_state: dict[str, Any],
        proposed_value: Any | None,
        reviewer_name: str,
        institution: str,
        notes: str,
    ) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        iid = _escape_zcql(item_id)
        rows = self._zcql(f"SELECT ROWID FROM expert_review_items WHERE item_id = '{iid}' LIMIT 1")
        prop_json = json.dumps(proposed_value, ensure_ascii=False) if proposed_value is not None else ""
        data = {
            "item_id": item_id,
            "file_name": file_name,
            "json_path": json_path,
            "status": status,
            "proposed_value_json": prop_json,
            "reviewer_name": reviewer_name.strip(),
            "institution": institution.strip(),
            "notes": notes.strip(),
            "updated_at": now,
        }
        if rows:
            rid = _extract_row_dict(rows[0], "expert_review_items").get("ROWID")
            self._update_row("expert_review_items", str(rid), data)
        else:
            self._insert_row("expert_review_items", data)
        after_state = {
            "item_id": item_id,
            "file": file_name,
            "json_path": json_path,
            "status": status,
            "proposed_value": proposed_value,
            "reviewer_name": reviewer_name.strip(),
            "institution": institution.strip(),
            "notes": notes.strip(),
            "updated_at": now,
        }
        self._insert_row(
            "expert_review_audit",
            {
                "item_id": item_id,
                "action": action,
                "reviewer_name": reviewer_name.strip(),
                "institution": institution.strip(),
                "notes": notes.strip(),
                "before_json": json.dumps(before_state, ensure_ascii=False),
                "after_json": json.dumps(after_state, ensure_ascii=False),
                "created_at": now,
            },
        )
        return after_state

    def list_review_audit_log(self, limit: int = 100) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 300))
        rows = self._zcql(f"SELECT * FROM expert_review_audit ORDER BY created_at DESC LIMIT {safe_limit}")
        out: list[dict[str, Any]] = []
        for item in rows:
            r = _extract_row_dict(item, "expert_review_audit")
            out.append(
                {
                    "id": str(r.get("ROWID") or ""),
                    "item_id": str(r.get("item_id") or ""),
                    "action": str(r.get("action") or ""),
                    "reviewer_name": str(r.get("reviewer_name") or ""),
                    "institution": str(r.get("institution") or ""),
                    "notes": str(r.get("notes") or ""),
                    "before": json.loads(str(r.get("before_json") or "{}")),
                    "after": json.loads(str(r.get("after_json") or "{}")),
                    "created_at": str(r.get("created_at") or ""),
                }
            )
        return out

    def record_review_signoff(
        self, *, reviewer_name: str, institution: str, rules_version: str
    ) -> dict[str, str]:
        now = datetime.now(UTC).isoformat()
        self._insert_row(
            "expert_review_signoff",
            {
                "reviewer_name": reviewer_name.strip(),
                "institution": institution.strip(),
                "rules_version": rules_version.strip(),
                "reviewed_at": now,
            },
        )
        return {
            "reviewer_name": reviewer_name.strip(),
            "institution": institution.strip(),
            "rules_version": rules_version.strip(),
            "reviewed_at": now,
        }

    def get_latest_review_signoff(self) -> dict[str, Any] | None:
        rows = self._zcql(
            "SELECT reviewer_name, institution, rules_version, reviewed_at "
            "FROM expert_review_signoff ORDER BY reviewed_at DESC LIMIT 1"
        )
        if not rows:
            return None
        r = _extract_row_dict(rows[0], "expert_review_signoff")
        return {
            "reviewer_name": str(r.get("reviewer_name") or ""),
            "institution": str(r.get("institution") or ""),
            "rules_version": str(r.get("rules_version") or ""),
            "reviewed_at": str(r.get("reviewed_at") or ""),
        }
