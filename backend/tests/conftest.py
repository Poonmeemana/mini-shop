"""Shared test fixtures.

Supports two modes:
1. If TEST_DATABASE_URL env var is set, uses that PostgreSQL instance directly.
2. If Docker is available, uses testcontainers to spin up a PostgreSQL container.
"""

import asyncio
import os
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Try testcontainers, fall back gracefully
try:
    from testcontainers.postgres import PostgresContainer
    HAS_TESTCONTAINERS = True
except ImportError:
    HAS_TESTCONTAINERS = False


@pytest.fixture(scope="session")
def event_loop():
    """Create a session-scoped event loop."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def database_url():
    """Get async database URL for tests.

    Priority:
    1. TEST_DATABASE_URL env var (must be asyncpg URL)
    2. Testcontainers (if available + Docker running)
    """
    env_url = os.environ.get("TEST_DATABASE_URL")
    if env_url:
        yield env_url
        return

    if HAS_TESTCONTAINERS:
        with PostgresContainer("postgres:16-alpine") as postgres:
            url = postgres.get_connection_url()
            async_url = url.replace("psycopg2", "asyncpg")
            yield async_url
            return

    # Fallback: local PostgreSQL
    yield "postgresql+asyncpg://postgres:postgres@localhost:5432/minishop_test"


@pytest_asyncio.fixture(scope="session")
async def setup_database(database_url):
    """Create the database schema once for the test session."""
    engine = create_async_engine(database_url, echo=False)

    async with engine.begin() as conn:
        # Drop and recreate schema for clean test state
        await conn.execute(text("DROP SCHEMA IF EXISTS app CASCADE"))
        # Read and execute the schema SQL
        schema_path = Path(__file__).parent.parent / "database" / "schema.sql"
        sql = schema_path.read_text(encoding="utf-8")
        await conn.execute(text(sql))

    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(setup_database):
    """Provide a transactional database session that rolls back after each test."""
    async_session = async_sessionmaker(
        setup_database, class_=AsyncSession, expire_on_commit=False
    )

    async with setup_database.connect() as conn:
        await conn.execute(text("SET search_path TO app, public"))
        await conn.begin()

        session = AsyncSession(bind=conn, expire_on_commit=False)
        await session.execute(text("SET search_path TO app, public"))

        yield session

        await session.close()
        await conn.rollback()


@pytest_asyncio.fixture
async def app_client(setup_database, database_url):
    """Create a test client with the real database."""
    # Override settings
    os.environ["DATABASE_URL"] = database_url
    os.environ["AUTH_SECRET"] = "test-secret-key"
    os.environ["DEBUG"] = "true"

    # Clear cached settings
    from app.config import get_settings
    get_settings.cache_clear()

    # Import after setting env vars
    from app.main import app
    from app.database import get_db

    # Override the database dependency
    engine = create_async_engine(database_url, echo=False)
    test_session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    async def override_get_db():
        async with test_session_factory() as session:
            await session.execute(text("SET search_path TO app, public"))
            yield session

    app.dependency_overrides[get_db] = override_get_db

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()
    await engine.dispose()
    get_settings.cache_clear()


def make_auth_header(user_id: str = "00000000-0000-0000-0000-000000000001",
                     role: str = "admin",
                     email: str = "admin@test.com") -> dict:
    """Create a JWT auth header for testing."""
    from jose import jwt
    token = jwt.encode(
        {"sub": user_id, "role": role, "email": email, "name": "Test User"},
        "test-secret-key",
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


def get_admin_headers():
    return make_auth_header(role="admin")


def get_customer_headers(user_id: str = "00000000-0000-0000-0000-000000000002"):
    return make_auth_header(user_id=user_id, role="customer", email="customer@test.com")
