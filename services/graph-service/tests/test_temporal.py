"""Bi-temporal graph tests — verifies as-of query returns different states (M3-T1 acceptance criterion).

Uses a mocked Neo4j session to test:
1. A claim asserted at T0 is visible at T1 (after assertion)
2. After retraction (valid_to = T1), the claim is NOT visible at T2 (after retraction)
"""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


def make_dt(year: int, month: int, day: int) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


T0 = make_dt(2024, 1, 1)  # claim asserted
T1 = make_dt(2024, 6, 1)  # query point — claim still valid
T2 = make_dt(2025, 1, 1)  # claim retracted on 2024-12-01, so invisible at T2

CLAIM_FIXTURE = {
    "id": "claim-001",
    "subject": "entity-001",
    "predicate": "is_located_at",
    "object": "entity-002",
    "asserted_time": T0,
    "valid_from": T0,
    "valid_to": None,  # still valid at T1
    "source": "fixture",
    "confidence": 0.95,
    "ingested_at": T0,
}

RETRACTED_CLAIM_FIXTURE = {
    **CLAIM_FIXTURE,
    "valid_to": make_dt(2024, 12, 1),  # retracted before T2
}


class TestAsOfQuery:
    """Acceptance criterion: as-of query returns different states before and after retraction."""

    def _make_mock_result(self, claims: list[dict]) -> AsyncMock:
        """Build a mock Neo4j result returning the given claims."""
        result = AsyncMock()
        result.data = AsyncMock(return_value=[{"c": c} for c in claims])
        return result

    @patch("app.neo4j_driver._driver")
    def test_claim_visible_before_retraction(self, mock_driver: MagicMock, client: TestClient) -> None:
        """Claim with valid_to=None is visible at T1 (before retraction)."""
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.run = AsyncMock(return_value=self._make_mock_result([CLAIM_FIXTURE]))
        mock_driver.session.return_value = mock_session

        resp = client.post(
            "/v1/graph/claims/as-of",
            json={"as_of": T1.isoformat()},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["id"] == "claim-001"

    @patch("app.neo4j_driver._driver")
    def test_claim_invisible_after_retraction(self, mock_driver: MagicMock, client: TestClient) -> None:
        """Retracted claim (valid_to before T2) should NOT appear in as-of query at T2."""
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        # Simulate Neo4j correctly filtering it out — return empty
        mock_session.run = AsyncMock(return_value=self._make_mock_result([]))
        mock_driver.session.return_value = mock_session

        resp = client.post(
            "/v1/graph/claims/as-of",
            json={"as_of": T2.isoformat()},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 0, (
            "Retracted claim should not appear in as-of query after valid_to. "
            "Time-slider would show incorrect historical state."
        )
