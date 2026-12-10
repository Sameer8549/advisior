"""Live Vision test on backend/tests/fixtures/soil_card.jpg (budget-capped)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

pytestmark = pytest.mark.live

FIXTURE_CARD = Path(__file__).resolve().parent / "fixtures" / "soil_card.jpg"


def test_live_soil_card_fixture_sarvam_vision(tmp_path: Path) -> None:
    settings = Settings()
    if not settings.SARVAM_API_KEY.strip():
        pytest.skip("SARVAM_API_KEY missing in backend/.env")
    if not FIXTURE_CARD.is_file():
        pytest.skip("backend/tests/fixtures/soil_card.jpg missing")

    settings.DB_PATH = str(tmp_path / "live_sc.db")
    app = create_app(settings)
    with TestClient(app) as client:
        r = client.post(
            "/v1/soil-card/parse?lang=en",
            files={"file": ("soil_card.jpg", FIXTURE_CARD.read_bytes(), "image/jpeg")},
        )
        assert r.status_code == 200
        body = r.json()
        print(
            f"\nLIVE SOIL CARD PARSE -> status={body['status']}, fallback={body['fallback']} "
            f"({body['fallback_reason']}), confidence={body['confidence']}, "
            f"n={body['n']}, p={body['p']}, k={body['k']}, ph={body['ph']}, "
            f"ec={body['ec']}, oc={body['organic_carbon']}, "
            f"uncertain={[u['field'] + ':' + u['reason'] for u in body['uncertain_fields']]}, "
            f"card_recommendations={body['card_recommendations']}"
        )
        assert body["in_memory_only"] is True
        assert body["recommendations_label"] == "from your card"
        assert 0.0 <= body["confidence"] <= 1.0
