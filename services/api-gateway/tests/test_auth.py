"""Tests for authentication endpoints."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def test_register_and_login(client: AsyncClient) -> None:
    """Users can register and receive a valid JWT."""
    reg = await client.post(
        "/auth/register",
        json={"email": "test@example.com", "password": "strongPass1!", "role": "viewer"},
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["email"] == "test@example.com"
    assert "hashed_password" not in data

    login = await client.post(
        "/auth/token",
        data={"username": "test@example.com", "password": "strongPass1!"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert login.status_code == 200
    tokens = login.json()
    assert "access_token" in tokens
    assert tokens["token_type"] == "bearer"


async def test_register_duplicate_email(client: AsyncClient) -> None:
    """Registering with an existing email returns 409."""
    payload = {"email": "dup@example.com", "password": "pass1!", "role": "viewer"}
    await client.post("/auth/register", json=payload)
    resp = await client.post("/auth/register", json=payload)
    assert resp.status_code == 409


async def test_login_wrong_password(client: AsyncClient) -> None:
    """Login with wrong password returns 401."""
    await client.post(
        "/auth/register",
        json={"email": "wrongpw@example.com", "password": "correct", "role": "viewer"},
    )
    resp = await client.post(
        "/auth/token",
        data={"username": "wrongpw@example.com", "password": "wrong"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 401


async def test_unauthenticated_cases_returns_401(client: AsyncClient) -> None:
    """Accessing /cases without a token returns 401."""
    resp = await client.get("/cases")
    assert resp.status_code == 401
