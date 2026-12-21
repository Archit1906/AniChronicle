from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, create_async_engine

from app.config import settings


@lru_cache
def engine() -> AsyncEngine:
    url = settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL is not configured")
    if not url.startswith("postgresql+psycopg://"):
        raise RuntimeError("PostgreSQL with psycopg is required")
    return create_async_engine(
        url,
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=2,
        pool_timeout=5,
        connect_args={"connect_timeout": 5},
        hide_parameters=True,
    )


async def runtime_role_is_restricted(connection: AsyncConnection | AsyncSession) -> bool:
    restricted = await connection.scalar(
        text("""
        SELECT current_user = 'ani_app' AND NOT rolsuper AND NOT rolbypassrls
          AND NOT rolcreaterole AND NOT rolcreatedb AND NOT rolreplication
          AND NOT pg_has_role(current_user, 'ani_migrator', 'MEMBER')
        FROM pg_roles WHERE rolname = current_user
    """)
    )
    return restricted is True


@asynccontextmanager
async def owned_transaction(
    verified_subject: UUID, db_engine: AsyncEngine | None = None
) -> AsyncIterator[AsyncSession]:
    """Only pass a subject derived from a VERIFIED Auth token (Phase 3.4).

    Not an authentication function. Never expose user-provided IDs to this helper.
    Setting is transaction local: connection return cannot carry identity.
    """
    if not isinstance(verified_subject, UUID):
        raise TypeError("A verified UUID subject is required")
    async with AsyncSession(db_engine or engine(), expire_on_commit=False) as session:
        async with session.begin():
            if not await runtime_role_is_restricted(session):
                raise RuntimeError("Restricted ani_app database role required")
            await session.execute(
                text("SELECT set_config('ani.user_id', :subject, true)"),
                {"subject": str(verified_subject)},
            )
            yield session
