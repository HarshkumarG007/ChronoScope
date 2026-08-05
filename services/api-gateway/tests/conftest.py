"""Test fixtures for the API Gateway test suite."""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.auth.passwords import hash_password
from app.db import Base, get_db
from app.main import app
from app.models.user import User

# Use SQLite in-memory for tests (no Postgres required for unit tests)
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test.db"


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """Create test database engine."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine):
    """Yield a test database session."""
    factory = async_sessionmaker(bind=test_engine, expire_on_commit=False)
    async with factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_session: AsyncSession):
    """Yield an async HTTP test client with DB override."""

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


async def create_user_and_token(
    client: AsyncClient,
    email: str,
    password: str,
    role: str,
) -> str:
    """Helper: register a user and return a Bearer token.

    Args:
        client: Test HTTP client.
        email: User email.
        password: User password.
        role: RBAC role.

    Returns:
        Bearer token string.
    """
    reg = await client.post("/auth/register", json={"email": email, "password": password, "role": role})
    assert reg.status_code == 201, reg.text

    login = await client.post(
        "/auth/token",
        data={"username": email, "password": password},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]
