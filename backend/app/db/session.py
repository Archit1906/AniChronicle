from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.config import settings


@lru_cache
def engine() -> AsyncEngine:
    url = settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL is not configured")
    if not url.startswith("postgresql+psycopg://"):
        raise RuntimeError("PostgreSQL with psycopg is required")
    return create_async_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2)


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
            restricted = await session.scalar(
                text("""
                SELECT current_user = 'ani_app' AND NOT rolsuper AND NOT rolbypassrls
                  AND NOT pg_has_role(current_user, 'ani_migrator', 'MEMBER')
                FROM pg_roles WHERE rolname = current_user
            """)
            )
            if restricted is not True:
                raise RuntimeError("Restricted ani_app database role required")
            await session.execute(
                text("SELECT set_config('ani.user_id', :subject, true)"),
                {"subject": str(verified_subject)},
            )
            yield session
