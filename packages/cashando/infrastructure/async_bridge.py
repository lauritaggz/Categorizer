"""Run async coroutines from sync Celery workers without sharing event loops."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cashando.config import Settings, get_settings


def run_async[T](coro: Coroutine[object, object, T]) -> T:
    """Execute a coroutine in a fresh event loop (Celery sync tasks)."""
    return asyncio.run(coro)


async def with_async_session[T](
    fn: Callable[[AsyncSession], Awaitable[T]],
    *,
    settings: Settings | None = None,
) -> T:
    """Open a short-lived async engine/session bound to the current loop."""
    cfg = settings or get_settings()
    engine = create_async_engine(cfg.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with factory() as session:
            return await fn(session)
    finally:
        await engine.dispose()
