from __future__ import annotations

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from trademind.core.config import get_settings

try:
    from pgvector.psycopg import register_vector_async
except ModuleNotFoundError:
    register_vector_async = None


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    engine = create_async_engine(
        settings.database_url,
        echo=settings.database_echo,
        pool_pre_ping=True,
    )

    if settings.database_url.startswith("postgresql"):

        @event.listens_for(engine.sync_engine, "connect")
        def _register_pgvector(dbapi_connection: object, _connection_record: object) -> None:
            run_async = getattr(dbapi_connection, "run_async", None)
            if run_async is not None and register_vector_async is not None:
                run_async(register_vector_async)

    return engine


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
