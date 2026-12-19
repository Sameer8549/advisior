"""Internal token-protected Expert Review Console router (disabled by default)."""

from __future__ import annotations

import hmac
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.config import get_settings
from app.services.expert_review import (
    build_export_pack,
    merge_review_state,
    scan_todo_verify_items,
)

router = APIRouter(prefix="/v1/review", tags=["review"])


class ReviewDecisionRequest(BaseModel):
    action: Literal["approved", "edited", "rejected"]
    reviewer_name: str = Field(..., min_length=2, max_length=120)
    institution: str = Field(..., min_length=2, max_length=160)
    notes: str = Field(default="", max_length=1000)
    proposed_value: dict[str, Any] | None = None
    record_signoff: bool = False


def _require_review_auth(request: Request) -> None:
    """Fail closed: 404 when disabled, 401 when token missing or invalid."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    if not settings.EXPERT_REVIEW_ENABLED:
        raise HTTPException(status_code=404, detail="Expert review console is disabled.")
    expected = settings.EXPERT_REVIEW_TOKEN.strip()
    if not expected:
        raise HTTPException(status_code=403, detail="EXPERT_REVIEW_TOKEN is not configured.")
    provided = (request.headers.get("x-review-token") or "").strip()
    if not provided or not hmac.compare_digest(expected, provided):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Review-Token.")


@router.get("/badge")
async def get_review_badge(request: Request) -> dict[str, Any]:
    """Public read-only sign-off badge; returns approved=false until a human approves."""
    storage = request.app.state.storage
    signoff = storage.get_latest_review_signoff()
    if not signoff:
        return {"approved": False}
    return {
        "approved": True,
        "reviewer_name": signoff["reviewer_name"],
        "institution": signoff["institution"],
        "reviewed_at": signoff["reviewed_at"],
        "rules_version": signoff["rules_version"],
    }


@router.get("/items")
async def list_review_items(
    request: Request,
    file: str = Query(default=""),
    status: str = Query(default=""),
    q: str = Query(default=""),
) -> dict[str, Any]:
    _require_review_auth(request)
    storage = request.app.state.storage
    scanned = scan_todo_verify_items()
    persisted = storage.list_review_decisions()
    items = merge_review_state(scanned, persisted)
    if file.strip():
        items = [i for i in items if i["file"] == file.strip()]
    if status.strip():
        items = [i for i in items if i["status"] == status.strip()]
    if q.strip():
        needle = q.strip().lower()
        items = [
            i
            for i in items
            if needle in i["item_id"].lower()
            or needle in i["json_path"].lower()
            or needle in i["source"].lower()
            or needle in str(i["current_value"]).lower()
        ]
    return {
        "total": len(scanned),
        "filtered": len(items),
        "files": sorted({i["file"] for i in scanned}),
        "items": items,
    }


@router.post("/items/{item_id}")
async def submit_review_decision(
    item_id: str,
    payload: ReviewDecisionRequest,
    request: Request,
) -> dict[str, Any]:
    _require_review_auth(request)
    settings = getattr(request.app.state, "settings", None) or get_settings()
    scanned_map = {item["item_id"]: item for item in scan_todo_verify_items()}
    if item_id not in scanned_map:
        raise HTTPException(status_code=404, detail=f"Unknown review item_id: {item_id}")
    if payload.action == "edited" and payload.proposed_value is None:
        raise HTTPException(status_code=422, detail="proposed_value is required when action='edited'.")

    storage = request.app.state.storage
    entry = scanned_map[item_id]
    now_iso = datetime.now(UTC).isoformat()
    before_state = storage.list_review_decisions().get(item_id) or {
        "status": "pending",
        "proposed_value": entry["current_value"],
    }
    after_state = storage.record_review_decision(
        item_id=item_id,
        file_name=entry["file"],
        json_path=entry["json_path"],
        action=payload.action,
        reviewer_name=payload.reviewer_name.strip(),
        institution=payload.institution.strip(),
        notes=payload.notes.strip(),
        before_value=before_state.get("proposed_value") or entry["current_value"],
        proposed_value=payload.proposed_value,
        now_iso=now_iso,
    )
    signoff = None
    if payload.record_signoff and payload.action in {"approved", "edited"}:
        signoff = storage.record_review_signoff(
            reviewer_name=payload.reviewer_name.strip(),
            institution=payload.institution.strip(),
            rules_version=settings.RULES_VERSION,
            reviewed_at=now_iso,
        )
    return {"item": after_state, "signoff": signoff}


@router.get("/audit")
async def list_review_audit(
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    _require_review_auth(request)
    storage = request.app.state.storage
    entries = storage.list_review_audit_log(limit=limit)
    return {"count": len(entries), "entries": entries}


@router.get("/export")
async def export_review_pack(request: Request) -> dict[str, Any]:
    _require_review_auth(request)
    settings = getattr(request.app.state, "settings", None) or get_settings()
    storage = request.app.state.storage
    scanned = scan_todo_verify_items()
    persisted = storage.list_review_decisions()
    merged = merge_review_state(scanned, persisted)
    signoff = storage.get_latest_review_signoff()
    return build_export_pack(
        rules_version=settings.RULES_VERSION,
        merged_items=merged,
        signoff=signoff,
    )
