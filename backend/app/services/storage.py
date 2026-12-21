"""Storage adapter (SQLite dev / unverified ephemeral Catalyst notice, aggregate anonymous data)."""

from __future__ import annotations

import logging
import sqlite3
import uuid
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config import Settings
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
    SoilTest,
    StatsResponse,
)

logger = logging.getLogger("advisior.storage")


class StorageAdapter(ABC):
    """Abstract storage interface allowing dev SQLite vs verified Catalyst Data Store backend."""

    @abstractmethod
    def persistence_status(self) -> dict[str, Any]:
        """Return persistence backend status and ephemeral data-loss warning if applicable."""

    @abstractmethod
    def save_field(self, payload: SavedFieldCreate) -> SavedFieldOut:
        """Store an anonymous saved field profile (rounded coordinates, zero PII)."""

    @abstractmethod
    def list_fields(self, anonymous_id: str) -> list[SavedFieldOut]:
        """List saved fields belonging to an anonymous client ID."""

    @abstractmethod
    def get_field(self, field_id: str) -> SavedFieldOut | None:
        """Fetch a saved field by ID."""

    @abstractmethod
    def update_field_stage(self, field_id: str, payload: FieldStageUpdate) -> SavedFieldOut | None:
        """Update stage_override and/or sowing_date for a saved field."""

    @abstractmethod
    def upsert_action_state(self, field_id: str, payload: FieldActionStateRequest) -> FieldActionStateOut:
        """Persist Done/Snooze/Dismiss state for a field's daily action."""

    @abstractmethod
    def list_action_states(self, field_id: str) -> list[FieldActionStateOut]:
        """List persisted action states for a field."""

    @abstractmethod
    def record_field_history(self, field_id: str, payload: FieldSeasonHistoryCreate) -> FieldSeasonHistoryOut:
        """Store a post-harvest season check-in entry for a saved field."""

    @abstractmethod
    def list_field_history(self, field_id: str) -> list[FieldSeasonHistoryOut]:
        """List past-season check-in history for a field."""

    @abstractmethod
    def upsert_push_subscription(self, sub: PushSubscribeRequest) -> str:
        """Save or update a Web Push subscription tied only to anonymous_id and rounded coords."""

    @abstractmethod
    def delete_push_subscription(self, endpoint: str) -> bool:
        """Remove a Web Push subscription by endpoint."""

    @abstractmethod
    def list_push_subscriptions(self) -> list[dict[str, Any]]:
        """List stored Web Push subscriptions for reminder evaluation."""

    @abstractmethod
    def record_feedback(self, fb: FeedbackRequest) -> tuple[str, str]:
        """Store anonymous feedback rating cleanly."""

    @abstractmethod
    def get_aggregate_stats(self) -> StatsResponse:
        """Return strictly aggregate stats with zero individual records or personal IDs."""

    @abstractmethod
    def export_all(self) -> dict[str, Any]:
        """Export non-PII tables for backup against ephemeral AppSail filesystem resets."""


class SQLiteStorageAdapter(StorageAdapter):
    """SQLite storage backend for development and local/single-node environments."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.db_path = Path(settings.resolved_db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=3.0)
        conn.row_factory = sqlite3.Row
        return conn

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS _health (id INTEGER PRIMARY KEY)")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS saved_fields (
                    id TEXT PRIMARY KEY,
                    anonymous_id TEXT NOT NULL,
                    field_label TEXT NOT NULL,
                    soil TEXT NOT NULL,
                    season TEXT NOT NULL,
                    rain TEXT NOT NULL,
                    water TEXT NOT NULL,
                    crop_id TEXT NOT NULL,
                    lat_round REAL NOT NULL,
                    lon_round REAL NOT NULL,
                    sowing_date TEXT,
                    soil_test_json TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(saved_fields)").fetchall()}
            if "soil_test_json" not in cols:
                conn.execute("ALTER TABLE saved_fields ADD COLUMN soil_test_json TEXT")
            if "stage_override" not in cols:
                conn.execute("ALTER TABLE saved_fields ADD COLUMN stage_override TEXT")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS field_action_states (
                    field_id TEXT NOT NULL,
                    action_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    snooze_until TEXT,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (field_id, action_key)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS field_season_history (
                    id TEXT PRIMARY KEY,
                    field_id TEXT NOT NULL,
                    anonymous_id TEXT NOT NULL,
                    crop_id TEXT NOT NULL,
                    season TEXT NOT NULL,
                    sowing_date TEXT,
                    harvest_date TEXT,
                    outcome_rating TEXT NOT NULL,
                    notes_short TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS push_subscriptions (
                    id TEXT PRIMARY KEY,
                    anonymous_id TEXT NOT NULL,
                    endpoint TEXT UNIQUE NOT NULL,
                    p256dh TEXT NOT NULL,
                    auth TEXT NOT NULL,
                    lat_round REAL NOT NULL,
                    lon_round REAL NOT NULL,
                    crop_id TEXT NOT NULL,
                    season TEXT NOT NULL,
                    lang TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                    id TEXT PRIMARY KEY,
                    anonymous_id TEXT NOT NULL,
                    rating INTEGER NOT NULL,
                    helpful INTEGER NOT NULL,
                    crop_id TEXT,
                    lang TEXT NOT NULL,
                    category TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS insights_archive_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    fetched_at TEXT NOT NULL,
                    created_epoch REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS whatsapp_sessions (
                    phone_hash TEXT PRIMARY KEY,
                    locale TEXT,
                    opted_in INTEGER NOT NULL DEFAULT 0,
                    opted_out INTEGER NOT NULL DEFAULT 0,
                    step TEXT NOT NULL DEFAULT 'welcome',
                    answers_json TEXT NOT NULL DEFAULT '{}',
                    expires_at_epoch REAL NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS whatsapp_seen_messages (
                    message_key TEXT PRIMARY KEY,
                    expires_at_epoch REAL NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS whatsapp_outbound_usage (
                    month_key TEXT PRIMARY KEY,
                    count INTEGER NOT NULL DEFAULT 0,
                    cap_notified INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expert_review_items (
                    item_id TEXT PRIMARY KEY,
                    file_name TEXT NOT NULL,
                    json_path TEXT NOT NULL,
                    status TEXT NOT NULL,
                    proposed_value_json TEXT,
                    reviewer_name TEXT NOT NULL,
                    institution TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expert_review_audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    institution TEXT NOT NULL,
                    before_json TEXT,
                    after_json TEXT,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expert_review_signoff (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reviewer_name TEXT NOT NULL,
                    institution TEXT NOT NULL,
                    rules_version TEXT NOT NULL,
                    reviewed_at TEXT NOT NULL
                )
                """
            )

    def list_review_decisions(self) -> dict[str, dict[str, Any]]:
        """Load persisted expert review decisions keyed by item_id."""
        import json

        with self._connect() as conn:
            rows = conn.execute(
                "SELECT item_id, file_name, json_path, status, proposed_value_json, "
                "reviewer_name, institution, notes, updated_at FROM expert_review_items"
            ).fetchall()
        out: dict[str, dict[str, Any]] = {}
        for r in rows:
            raw_prop = r["proposed_value_json"]
            prop = json.loads(str(raw_prop)) if raw_prop else None
            out[str(r["item_id"])] = {
                "item_id": str(r["item_id"]),
                "file": str(r["file_name"]),
                "json_path": str(r["json_path"]),
                "status": str(r["status"]),
                "proposed_value": prop,
                "reviewer_name": str(r["reviewer_name"]),
                "institution": str(r["institution"]),
                "notes": str(r["notes"]),
                "updated_at": str(r["updated_at"]),
            }
        return out

    def record_review_decision(
        self,
        *,
        item_id: str,
        file_name: str,
        json_path: str,
        action: str,
        reviewer_name: str,
        institution: str,
        notes: str,
        before_value: Any,
        proposed_value: Any,
        now_iso: str,
    ) -> dict[str, Any]:
        """Upsert review decision and append immutable audit log row."""
        import json

        prop_json = json.dumps(proposed_value, ensure_ascii=False) if proposed_value is not None else None
        before_json = json.dumps(before_value, ensure_ascii=False) if before_value is not None else None
        after_json = prop_json if action == "edited" else before_json
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO expert_review_items (
                    item_id, file_name, json_path, status, proposed_value_json,
                    reviewer_name, institution, notes, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_id) DO UPDATE SET
                    status = excluded.status,
                    proposed_value_json = excluded.proposed_value_json,
                    reviewer_name = excluded.reviewer_name,
                    institution = excluded.institution,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                """,
                (
                    item_id,
                    file_name,
                    json_path,
                    action,
                    prop_json,
                    reviewer_name,
                    institution,
                    notes,
                    now_iso,
                ),
            )
            conn.execute(
                """
                INSERT INTO expert_review_audit_log (
                    item_id, action, actor, institution, before_json, after_json, notes, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (item_id, action, reviewer_name, institution, before_json, after_json, notes, now_iso),
            )
        return {
            "item_id": item_id,
            "file": file_name,
            "json_path": json_path,
            "status": action,
            "proposed_value": proposed_value,
            "reviewer_name": reviewer_name,
            "institution": institution,
            "notes": notes,
            "updated_at": now_iso,
        }

    def list_review_audit_log(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return newest-first append-only expert review audit entries."""
        import json

        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, item_id, action, actor, institution, before_json, after_json, notes, created_at "
                "FROM expert_review_audit_log ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "item_id": str(r["item_id"]),
                "action": str(r["action"]),
                "actor": str(r["actor"]),
                "institution": str(r["institution"]),
                "before": json.loads(str(r["before_json"])) if r["before_json"] else None,
                "after": json.loads(str(r["after_json"])) if r["after_json"] else None,
                "notes": str(r["notes"]),
                "created_at": str(r["created_at"]),
            }
            for r in rows
        ]

    def record_review_signoff(
        self,
        *,
        reviewer_name: str,
        institution: str,
        rules_version: str,
        reviewed_at: str,
    ) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO expert_review_signoff (reviewer_name, institution, rules_version, reviewed_at) "
                "VALUES (?, ?, ?, ?)",
                (reviewer_name, institution, rules_version, reviewed_at),
            )
        return {
            "reviewer_name": reviewer_name,
            "institution": institution,
            "rules_version": rules_version,
            "reviewed_at": reviewed_at,
        }

    def get_latest_review_signoff(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT reviewer_name, institution, rules_version, reviewed_at "
                "FROM expert_review_signoff ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if not row:
            return None
        return {
            "reviewer_name": str(row["reviewer_name"]),
            "institution": str(row["institution"]),
            "rules_version": str(row["rules_version"]),
            "reviewed_at": str(row["reviewed_at"]),
        }

    def get_archive_cache(self, cache_key: str, max_age_s: float) -> tuple[str, str, float] | None:
        """Fetch cached Open-Meteo archive JSON if present and within TTL."""
        import time

        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json, fetched_at, created_epoch FROM insights_archive_cache "
                "WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
        if not row:
            return None
        age = max(0.0, time.time() - float(row["created_epoch"]))
        if age > max_age_s:
            return None
        return str(row["payload_json"]), str(row["fetched_at"]), round(age, 2)

    def set_archive_cache(self, cache_key: str, payload_json: str, fetched_at: str) -> None:
        """Persist 0.1-degree rounded historical archive JSON for long-term reuse."""
        import time

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO insights_archive_cache (cache_key, payload_json, fetched_at, created_epoch)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    fetched_at = excluded.fetched_at,
                    created_epoch = excluded.created_epoch
                """,
                (cache_key, payload_json, fetched_at, time.time()),
            )

    def prune_expired_whatsapp_state(self, now_epoch: float | None = None) -> tuple[int, int]:
        """Delete expired WhatsApp sessions and seen-message idempotency keys."""
        import time

        now = time.time() if now_epoch is None else now_epoch
        with self._connect() as conn:
            s_cur = conn.execute(
                "DELETE FROM whatsapp_sessions WHERE expires_at_epoch <= ? AND opted_out = 0",
                (now,),
            )
            m_cur = conn.execute(
                "DELETE FROM whatsapp_seen_messages WHERE expires_at_epoch <= ?",
                (now,),
            )
        return int(s_cur.rowcount or 0), int(m_cur.rowcount or 0)

    def claim_whatsapp_message(self, message_key: str, *, ttl_hours: int) -> bool:
        """Atomically record a provider message key; return False if already seen (replay)."""
        import time

        now = time.time()
        self.prune_expired_whatsapp_state(now)
        expires_at = now + max(1, ttl_hours) * 3600.0
        now_iso = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO whatsapp_seen_messages (message_key, expires_at_epoch, created_at)
                VALUES (?, ?, ?)
                """,
                (message_key, expires_at, now_iso),
            )
        return cur.rowcount == 1

    def get_whatsapp_session(self, phone_hash: str) -> dict[str, Any] | None:
        """Load non-expired WhatsApp session (or opted-out flag) keyed strictly by phone_hash."""
        import json
        import time

        now = time.time()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT phone_hash, locale, opted_in, opted_out, step, answers_json,
                       expires_at_epoch, updated_at
                FROM whatsapp_sessions
                WHERE phone_hash = ?
                """,
                (phone_hash,),
            ).fetchone()
        if not row:
            return None
        if int(row["opted_out"]) == 0 and float(row["expires_at_epoch"]) <= now:
            with self._connect() as conn:
                conn.execute("DELETE FROM whatsapp_sessions WHERE phone_hash = ?", (phone_hash,))
            return None
        try:
            answers = json.loads(str(row["answers_json"] or "{}"))
            if not isinstance(answers, dict):
                answers = {}
        except ValueError:
            answers = {}
        return {
            "phone_hash": str(row["phone_hash"]),
            "locale": str(row["locale"]) if row["locale"] else None,
            "opted_in": bool(row["opted_in"]),
            "opted_out": bool(row["opted_out"]),
            "step": str(row["step"]),
            "answers": answers,
            "expires_at_epoch": float(row["expires_at_epoch"]),
            "updated_at": str(row["updated_at"]),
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
        """Persist minimal expiring WhatsApp session state (zero raw phone, text, or audio)."""
        import json
        import time

        now = time.time()
        expires_at = now + max(5, ttl_minutes) * 60.0
        now_iso = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO whatsapp_sessions (
                    phone_hash, locale, opted_in, opted_out, step, answers_json,
                    expires_at_epoch, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(phone_hash) DO UPDATE SET
                    locale = excluded.locale,
                    opted_in = excluded.opted_in,
                    opted_out = excluded.opted_out,
                    step = excluded.step,
                    answers_json = excluded.answers_json,
                    expires_at_epoch = excluded.expires_at_epoch,
                    updated_at = excluded.updated_at
                """,
                (
                    phone_hash,
                    locale,
                    1 if opted_in else 0,
                    1 if opted_out else 0,
                    step,
                    json.dumps(answers, ensure_ascii=False),
                    expires_at,
                    now_iso,
                ),
            )

    def delete_whatsapp_session(self, phone_hash: str) -> bool:
        """Permanently delete a user's WhatsApp session & opt-in/out row ('delete my data')."""
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM whatsapp_sessions WHERE phone_hash = ?",
                (phone_hash,),
            )
        return (cur.rowcount or 0) > 0

    def reserve_whatsapp_outbound(self, month_key: str, *, cap: int) -> tuple[bool, bool, int]:
        """Atomically check & increment monthly outbound WhatsApp message count.

        Returns (allowed, send_cap_notice_once, current_count). Zero PII stored.
        """
        now_iso = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO whatsapp_outbound_usage
                    (month_key, count, cap_notified, updated_at)
                VALUES (?, 0, 0, ?)
                """,
                (month_key, now_iso),
            )
            row = conn.execute(
                "SELECT count, cap_notified FROM whatsapp_outbound_usage WHERE month_key = ?",
                (month_key,),
            ).fetchone()
            cur_count = int(row["count"]) if row else 0
            notified = bool(row["cap_notified"]) if row else False
            if cur_count >= cap:
                if not notified:
                    conn.execute(
                        """
                        UPDATE whatsapp_outbound_usage
                        SET cap_notified = 1, updated_at = ?
                        WHERE month_key = ?
                        """,
                        (now_iso, month_key),
                    )
                    return False, True, cur_count
                return False, False, cur_count
            new_count = cur_count + 1
            conn.execute(
                """
                UPDATE whatsapp_outbound_usage
                SET count = ?, updated_at = ?
                WHERE month_key = ?
                """,
                (new_count, now_iso, month_key),
            )
            return True, False, new_count

    def get_whatsapp_outbound_usage(self, month_key: str) -> dict[str, Any]:
        """Return aggregate monthly outbound WhatsApp usage (zero PII)."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT count, cap_notified, updated_at FROM whatsapp_outbound_usage WHERE month_key = ?",
                (month_key,),
            ).fetchone()
        if row is None:
            return {"month": month_key, "count": 0, "cap_notified": False, "updated_at": None}
        return {
            "month": month_key,
            "count": int(row["count"]),
            "cap_notified": bool(row["cap_notified"]),
            "updated_at": str(row["updated_at"]),
        }

    def persistence_status(self) -> dict[str, Any]:
        verified = self.settings.PERSISTENT_STORE_VERIFIED
        backend = self.settings.STORAGE_BACKEND
        return {
            "backend": backend,
            "persistent_verified": verified,
            "data_loss_risk": not verified,
            "detail": (
                "Persistent store verified."
                if verified
                else (
                    "SQLite on local/Catalyst AppSail ephemeral disk: data is lost on container "
                    "restart/redeploy. Back up with scripts/export_storage.py or configure "
                    "Catalyst Data Store (requires verified deployment credentials)."
                )
            ),
        }

    @staticmethod
    def _row_to_saved_field(row: sqlite3.Row) -> SavedFieldOut:
        data = dict(row)
        raw_st = data.pop("soil_test_json", None)
        if raw_st:
            try:
                data["soil_test"] = SoilTest.model_validate_json(raw_st)
            except Exception:
                data["soil_test"] = None
        else:
            data["soil_test"] = None
        return SavedFieldOut(**data)

    def save_field(self, payload: SavedFieldCreate) -> SavedFieldOut:
        fid = f"fld_{uuid.uuid4().hex[:12]}"
        created = datetime.now(UTC).isoformat()
        lat_r = round(payload.lat, 2)
        lon_r = round(payload.lon, 2)
        soil_test_json = payload.soil_test.model_dump_json() if payload.soil_test else None
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO saved_fields (
                    id, anonymous_id, field_label, soil, season, rain, water,
                    crop_id, lat_round, lon_round, sowing_date, stage_override,
                    soil_test_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fid,
                    payload.anonymous_id,
                    payload.field_label,
                    payload.soil.value,
                    payload.season.value,
                    payload.rain.value,
                    payload.water.value,
                    payload.crop_id,
                    lat_r,
                    lon_r,
                    payload.sowing_date,
                    payload.stage_override,
                    soil_test_json,
                    created,
                ),
            )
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
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM saved_fields WHERE anonymous_id = ? ORDER BY created_at DESC LIMIT 50",
                (anonymous_id,),
            ).fetchall()
        return [self._row_to_saved_field(r) for r in rows]

    def get_field(self, field_id: str) -> SavedFieldOut | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM saved_fields WHERE id = ?", (field_id,)).fetchone()
        return self._row_to_saved_field(row) if row else None

    def update_field_stage(self, field_id: str, payload: FieldStageUpdate) -> SavedFieldOut | None:
        existing = self.get_field(field_id)
        if existing is None:
            return None
        new_override = (
            payload.stage_override
            if "stage_override" in payload.model_fields_set
            else existing.stage_override
        )
        new_sowing = (
            payload.sowing_date if "sowing_date" in payload.model_fields_set else existing.sowing_date
        )
        with self._connect() as conn:
            conn.execute(
                "UPDATE saved_fields SET stage_override = ?, sowing_date = ? WHERE id = ?",
                (new_override, new_sowing, field_id),
            )
        return self.get_field(field_id)

    def upsert_action_state(self, field_id: str, payload: FieldActionStateRequest) -> FieldActionStateOut:
        updated = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO field_action_states (field_id, action_key, status, snooze_until, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(field_id, action_key) DO UPDATE SET
                    status = excluded.status,
                    snooze_until = excluded.snooze_until,
                    updated_at = excluded.updated_at
                """,
                (field_id, payload.action_key, payload.status, payload.snooze_until, updated),
            )
        return FieldActionStateOut(
            field_id=field_id,
            action_key=payload.action_key,
            status=payload.status,
            snooze_until=payload.snooze_until,
            updated_at=updated,
        )

    def list_action_states(self, field_id: str) -> list[FieldActionStateOut]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM field_action_states WHERE field_id = ?",
                (field_id,),
            ).fetchall()
        return [FieldActionStateOut(**dict(r)) for r in rows]

    def record_field_history(self, field_id: str, payload: FieldSeasonHistoryCreate) -> FieldSeasonHistoryOut:
        hid = f"hist_{uuid.uuid4().hex[:12]}"
        created = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO field_season_history (
                    id, field_id, anonymous_id, crop_id, season, sowing_date,
                    harvest_date, outcome_rating, notes_short, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hid,
                    field_id,
                    payload.anonymous_id,
                    payload.crop_id,
                    payload.season.value,
                    payload.sowing_date,
                    payload.harvest_date,
                    payload.outcome_rating,
                    payload.notes_short.strip(),
                    created,
                ),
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
            notes_short=payload.notes_short.strip(),
            created_at=created,
        )

    def list_field_history(self, field_id: str) -> list[FieldSeasonHistoryOut]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM field_season_history WHERE field_id = ? ORDER BY created_at DESC LIMIT 20",
                (field_id,),
            ).fetchall()
        return [FieldSeasonHistoryOut(**dict(r)) for r in rows]

    def upsert_push_subscription(self, sub: PushSubscribeRequest) -> str:
        sid = f"sub_{uuid.uuid4().hex[:12]}"
        created = datetime.now(UTC).isoformat()
        lat_r = round(sub.lat, 2)
        lon_r = round(sub.lon, 2)
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM push_subscriptions WHERE endpoint = ?",
                (sub.endpoint,),
            ).fetchone()
            if existing:
                sid = str(existing["id"])
                conn.execute(
                    """
                    UPDATE push_subscriptions
                    SET anonymous_id = ?, p256dh = ?, auth = ?, lat_round = ?, lon_round = ?,
                        crop_id = ?, season = ?, lang = ?, created_at = ?
                    WHERE endpoint = ?
                    """,
                    (
                        sub.anonymous_id,
                        sub.keys.p256dh,
                        sub.keys.auth,
                        lat_r,
                        lon_r,
                        sub.crop_id,
                        sub.season.value,
                        sub.lang,
                        created,
                        sub.endpoint,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO push_subscriptions (
                        id, anonymous_id, endpoint, p256dh, auth, lat_round, lon_round,
                        crop_id, season, lang, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sid,
                        sub.anonymous_id,
                        sub.endpoint,
                        sub.keys.p256dh,
                        sub.keys.auth,
                        lat_r,
                        lon_r,
                        sub.crop_id,
                        sub.season.value,
                        sub.lang,
                        created,
                    ),
                )
        return sid

    def delete_push_subscription(self, endpoint: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,))
            return cur.rowcount > 0

    def list_push_subscriptions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM push_subscriptions ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]

    def record_feedback(self, fb: FeedbackRequest) -> tuple[str, str]:
        fid = f"fb_{uuid.uuid4().hex[:12]}"
        created = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO feedback (id, anonymous_id, rating, helpful, crop_id, lang, category, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fid,
                    fb.anonymous_id,
                    fb.rating,
                    1 if fb.helpful else 0,
                    fb.crop_id,
                    fb.lang,
                    fb.category,
                    created,
                ),
            )
        return fid, created

    def get_aggregate_stats(self) -> StatsResponse:
        pstatus = self.persistence_status()
        with self._connect() as conn:
            fb_agg = conn.execute(
                "SELECT COUNT(*) AS cnt, SUM(helpful) AS helpful_cnt, AVG(rating) AS avg_r FROM feedback"
            ).fetchone()
            fields_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM saved_fields").fetchone()["cnt"]
            push_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM push_subscriptions").fetchone()["cnt"]
            lang_rows = conn.execute("SELECT lang, COUNT(*) AS cnt FROM feedback GROUP BY lang").fetchall()
            crop_rows = conn.execute(
                """
                SELECT crop_id, COUNT(*) AS cnt
                FROM saved_fields
                GROUP BY crop_id
                ORDER BY cnt DESC
                LIMIT 5
                """
            ).fetchall()

        total_fb = int(fb_agg["cnt"] or 0)
        helpful_cnt = int(fb_agg["helpful_cnt"] or 0)
        avg_r = round(float(fb_agg["avg_r"]), 2) if fb_agg["avg_r"] is not None else None
        return StatsResponse(
            persistence_backend=str(pstatus["backend"]),
            persistent_store_verified=bool(pstatus["persistent_verified"]),
            data_loss_risk=bool(pstatus["data_loss_risk"]),
            total_feedback=total_fb,
            helpful_count=helpful_cnt,
            average_rating=avg_r,
            saved_fields_count=int(fields_cnt),
            push_subscriptions_count=int(push_cnt),
            feedback_by_lang={str(r["lang"]): int(r["cnt"]) for r in lang_rows},
            top_crops=[{"crop_id": str(r["crop_id"]), "count": int(r["cnt"])} for r in crop_rows],
        )

    def export_all(self) -> dict[str, Any]:
        with self._connect() as conn:
            fields = [dict(r) for r in conn.execute("SELECT * FROM saved_fields").fetchall()]
            feedback = [dict(r) for r in conn.execute("SELECT * FROM feedback").fetchall()]
            subs = [
                {
                    "id": str(r["id"]),
                    "anonymous_id": str(r["anonymous_id"]),
                    "lat_round": r["lat_round"],
                    "lon_round": r["lon_round"],
                    "crop_id": r["crop_id"],
                    "season": r["season"],
                    "lang": r["lang"],
                    "created_at": r["created_at"],
                }
                for r in conn.execute("SELECT * FROM push_subscriptions").fetchall()
            ]
        return {
            "exported_at": datetime.now(UTC).isoformat(),
            "persistence": self.persistence_status(),
            "stats": self.get_aggregate_stats().model_dump(),
            "saved_fields": fields,
            "push_subscriptions_redacted": subs,
            "feedback": feedback,
        }


def build_storage_adapter(settings: Settings) -> StorageAdapter:
    """Create configured storage adapter, falling back safely to SQLite with a clear warning."""
    if settings.STORAGE_BACKEND == "catalyst_datastore":
        has_creds = bool(
            settings.DATASTORE_PROJECT_ID.strip()
            and settings.DATASTORE_CLIENT_ID.strip()
            and settings.DATASTORE_CLIENT_SECRET.strip()
            and settings.DATASTORE_REFRESH_TOKEN.strip()
        )
        if has_creds and settings.PERSISTENT_STORE_VERIFIED:
            from app.services.catalyst_datastore import CatalystDataStoreAdapter

            return CatalystDataStoreAdapter(settings)
        logger.warning(
            "STORAGE_BACKEND=catalyst_datastore requested without verified credentials and "
            "PERSISTENT_STORE_VERIFIED=true; using SQLiteStorageAdapter."
        )
    elif not settings.PERSISTENT_STORE_VERIFIED:
        logger.warning(
            "Using SQLiteStorageAdapter without verified persistent store (ephemeral disk risk on AppSail)."
        )
    return SQLiteStorageAdapter(settings)
