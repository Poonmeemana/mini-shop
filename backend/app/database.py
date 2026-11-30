"""Async SQLAlchemy database engine and session management."""

from collections.abc import AsyncGenerator
from contextvars import ContextVar

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Context variable to hold current user ID for audit logging
current_user_id_var: ContextVar[str | None] = ContextVar("current_user_id", default=None)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async database session.

    Sets search_path to 'app,public' and optionally sets the
    app.current_user_id session variable for audit trigger logging.
    """
    async with async_session_factory() as session:
        await session.execute(text("SET search_path TO app, public"))

        # Set user context for audit logging if available
        user_id = current_user_id_var.get()
        if user_id:
            await session.execute(
                text(f"SET LOCAL app.current_user_id = '{user_id}'")
            )

        try:
            yield session
        finally:
            await session.close()
