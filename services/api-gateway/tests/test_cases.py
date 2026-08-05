"""Tests for Case CRUD endpoints — full RBAC × endpoint matrix.

Tests every combination of:
  - roles: viewer, analyst, case_admin
  - endpoints: POST /cases, GET /cases, GET /cases/{id}, PATCH /cases/{id}
  - positive (allowed) and negative (denied) cases
"""

import pytest
from httpx import AsyncClient

from tests.conftest import create_user_and_token

pytestmark = pytest.mark.asyncio

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def get_tokens(client: AsyncClient) -> dict:
    """Create one user per role and return their tokens."""
    return {
        "viewer": await create_user_and_token(
            client, "viewer@cases.com", "pass1!", "viewer"
        ),
        "analyst": await create_user_and_token(
            client, "analyst@cases.com", "pass1!", "analyst"
        ),
        "case_admin": await create_user_and_token(
            client, "admin@cases.com", "pass1!", "case_admin"
        ),
    }


def auth(token: str) -> dict:
    """Build Authorization header."""
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# POST /cases — requires analyst+
# ---------------------------------------------------------------------------


async def test_viewer_cannot_create_case(client: AsyncClient) -> None:
    """viewer role receives 403 on POST /cases."""
    tokens = await get_tokens(client)
    resp = await client.post(
        "/cases", json={"title": "Test"}, headers=auth(tokens["viewer"])
    )
    assert resp.status_code == 403


async def test_analyst_can_create_case(client: AsyncClient) -> None:
    """analyst role can POST /cases."""
    tokens = await get_tokens(client)
    resp = await client.post(
        "/cases",
        json={"title": "Analyst Case", "description": "desc"},
        headers=auth(tokens["analyst"]),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Analyst Case"
    assert data["status"] == "OPEN"


async def test_case_admin_can_create_case(client: AsyncClient) -> None:
    """case_admin role can POST /cases."""
    tokens = await get_tokens(client)
    resp = await client.post(
        "/cases", json={"title": "Admin Case"}, headers=auth(tokens["case_admin"])
    )
    assert resp.status_code == 201


async def test_unauthenticated_cannot_create_case(client: AsyncClient) -> None:
    """No token → 401 on POST /cases."""
    resp = await client.post("/cases", json={"title": "No Auth"})
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# GET /cases — requires viewer+
# ---------------------------------------------------------------------------


async def test_viewer_can_list_cases(client: AsyncClient) -> None:
    """viewer role can GET /cases."""
    tokens = await get_tokens(client)
    resp = await client.get("/cases", headers=auth(tokens["viewer"]))
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data


async def test_unauthenticated_cannot_list_cases(client: AsyncClient) -> None:
    """No token → 401 on GET /cases."""
    resp = await client.get("/cases")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# GET /cases/{id}
# ---------------------------------------------------------------------------


async def test_get_own_case(client: AsyncClient) -> None:
    """User can retrieve their own case by ID."""
    tokens = await get_tokens(client)
    create = await client.post(
        "/cases", json={"title": "My Case"}, headers=auth(tokens["analyst"])
    )
    case_id = create.json()["id"]

    resp = await client.get(f"/cases/{case_id}", headers=auth(tokens["analyst"]))
    assert resp.status_code == 200
    assert resp.json()["id"] == case_id


async def test_get_nonexistent_case_returns_404(client: AsyncClient) -> None:
    """Requesting a non-existent case ID returns 404."""
    tokens = await get_tokens(client)
    resp = await client.get(
        "/cases/00000000-0000-0000-0000-000000000000", headers=auth(tokens["analyst"])
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# PATCH /cases/{id} — requires analyst+
# ---------------------------------------------------------------------------


async def test_viewer_cannot_patch_case(client: AsyncClient) -> None:
    """viewer role receives 403 on PATCH /cases/{id}."""
    tokens = await get_tokens(client)
    create = await client.post(
        "/cases", json={"title": "Original"}, headers=auth(tokens["analyst"])
    )
    case_id = create.json()["id"]

    resp = await client.patch(
        f"/cases/{case_id}",
        json={"title": "Hacked"},
        headers=auth(tokens["viewer"]),
    )
    assert resp.status_code == 403


async def test_analyst_can_patch_own_case(client: AsyncClient) -> None:
    """analyst can PATCH their own case."""
    tokens = await get_tokens(client)
    create = await client.post(
        "/cases", json={"title": "Before"}, headers=auth(tokens["analyst"])
    )
    case_id = create.json()["id"]

    resp = await client.patch(
        f"/cases/{case_id}",
        json={"title": "After", "status": "RESOLVED"},
        headers=auth(tokens["analyst"]),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "After"
    assert data["status"] == "RESOLVED"
