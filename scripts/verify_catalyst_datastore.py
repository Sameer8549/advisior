"""Live smoke verifier for Zoho Catalyst Data Store (run after tables & OAuth env vars are set).

Never prints API keys, OAuth tokens, or client secrets. Performs a safe create -> read -> delete
check on a synthetic feedback row and verifies every required table responds to ZCQL.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.services.catalyst_datastore import (
    REQUIRED_CATALYST_TABLES,
    CatalystDataStoreAdapter,
)


def main() -> int:
    settings = get_settings()
    missing = [
        name
        for name, val in (
            ("DATASTORE_PROJECT_ID", settings.DATASTORE_PROJECT_ID),
            ("DATASTORE_CLIENT_ID", settings.DATASTORE_CLIENT_ID),
            ("DATASTORE_CLIENT_SECRET", settings.DATASTORE_CLIENT_SECRET),
            ("DATASTORE_REFRESH_TOKEN", settings.DATASTORE_REFRESH_TOKEN),
        )
        if not val.strip()
    ]
    if missing:
        print(f"BLOCKED: Missing Catalyst Data Store env vars: {', '.join(missing)}")
        return 2

    adapter = CatalystDataStoreAdapter(settings)
    print(
        f"Verifying Catalyst Data Store (dc={adapter.dc}, env={adapter.environment})..."
    )
    for table in REQUIRED_CATALYST_TABLES:
        adapter._zcql(f"SELECT ROWID FROM {table} LIMIT 1")
        print(f"  [OK] table={table}")

    # Synthetic round-trip on feedback (create -> query -> delete)
    marker = f"verify_{uuid.uuid4().hex[:10]}"
    inserted = adapter._insert_row(
        "feedback",
        {
            "feedback_id": marker,
            "anonymous_id": "verify_script",
            "rating": 5,
            "helpful": 1,
            "crop_id": "jowar",
            "lang": "en",
            "category": "general",
            "created_at": "2026-12-21T00:00:00+00:00",
        },
    )
    rid = str(inserted.get("ROWID") or "")
    assert rid, "Insert response missing ROWID"
    found = adapter._zcql(
        f"SELECT ROWID FROM feedback WHERE feedback_id = '{marker}' LIMIT 1"
    )
    assert len(found) == 1, "Inserted synthetic row not visible in ZCQL"
    adapter._delete_row("feedback", rid)
    print("  [OK] feedback create -> read -> delete round-trip verified")
    print(
        "PASS: CatalystDataStoreAdapter verified live. You may now set PERSISTENT_STORE_VERIFIED=true."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
