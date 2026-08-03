"""Unit tests for outbox dispatcher (Historia 1.1E)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cashando.auth.persist_access_code_request import OUTBOX_EVENT_TYPE
from cashando.config import Settings, get_settings
from cashando.infrastructure.clock import FixedClock
from cashando.models.entities import OutboxEvent
from cashando.models.enums import OutboxStatus
from cashando.outbox.dispatcher import DispatchOutboxService


@dataclass
class FakePublisher:
    published: list[uuid.UUID] = field(default_factory=list)
    fail: bool = False

    def publish_send_notification(self, outbox_event_id: uuid.UUID) -> None:
        if self.fail:
            raise RuntimeError("broker down")
        self.published.append(outbox_event_id)


@pytest.fixture
def settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()


@pytest.mark.asyncio
async def test_dispatcher_claims_available_and_publishes(settings: Settings) -> None:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    clock = FixedClock(datetime(2026, 8, 2, 23, 0, tzinfo=UTC))
    publisher = FakePublisher()
    event_id = uuid.uuid4()
    async with factory() as session:
        session.add(
            OutboxEvent(
                id=event_id,
                event_type=OUTBOX_EVENT_TYPE,
                aggregate_type="notification",
                aggregate_id=uuid.uuid4(),
                payload_safe={
                    "notification_id": str(uuid.uuid4()),
                    "access_code_id": str(uuid.uuid4()),
                },
                status=OutboxStatus.PENDING.value,
                available_at=clock.now() - timedelta(seconds=1),
            )
        )
        await session.commit()

    async with factory() as session:
        service = DispatchOutboxService(
            session=session, settings=settings, publisher=publisher, clock=clock
        )
        result = await service.execute()
        assert result["published"] == 1
        assert publisher.published == [event_id]

    async with factory() as session:
        row = (await session.execute(select(OutboxEvent).where(OutboxEvent.id == event_id))).scalar_one()
        assert row.status == OutboxStatus.PUBLISHED.value
        await session.delete(row)
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_dispatcher_skips_unknown_event_type(settings: Settings) -> None:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    clock = FixedClock(datetime(2026, 8, 2, 23, 5, tzinfo=UTC))
    publisher = FakePublisher()
    event_id = uuid.uuid4()
    async with factory() as session:
        session.add(
            OutboxEvent(
                id=event_id,
                event_type="other.event",
                aggregate_type="x",
                aggregate_id=uuid.uuid4(),
                payload_safe={},
                status=OutboxStatus.PENDING.value,
                available_at=clock.now() - timedelta(seconds=1),
            )
        )
        await session.commit()

    async with factory() as session:
        service = DispatchOutboxService(
            session=session, settings=settings, publisher=publisher, clock=clock
        )
        result = await service.execute()
        assert result["published"] == 0
        assert publisher.published == []

    async with factory() as session:
        row = (await session.execute(select(OutboxEvent).where(OutboxEvent.id == event_id))).scalar_one()
        assert row.status == OutboxStatus.PENDING.value
        await session.delete(row)
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_dispatcher_broker_failure_keeps_retryable(settings: Settings) -> None:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    clock = FixedClock(datetime(2026, 8, 2, 23, 10, tzinfo=UTC))
    publisher = FakePublisher(fail=True)
    event_id = uuid.uuid4()
    async with factory() as session:
        session.add(
            OutboxEvent(
                id=event_id,
                event_type=OUTBOX_EVENT_TYPE,
                aggregate_type="notification",
                aggregate_id=uuid.uuid4(),
                payload_safe={
                    "notification_id": str(uuid.uuid4()),
                    "access_code_id": str(uuid.uuid4()),
                },
                status=OutboxStatus.PENDING.value,
                available_at=clock.now() - timedelta(seconds=1),
            )
        )
        await session.commit()

    async with factory() as session:
        service = DispatchOutboxService(
            session=session, settings=settings, publisher=publisher, clock=clock
        )
        result = await service.execute()
        assert result["failed"] == 1
        assert result["published"] == 0

    async with factory() as session:
        row = (await session.execute(select(OutboxEvent).where(OutboxEvent.id == event_id))).scalar_one()
        assert row.status == OutboxStatus.FAILED_RETRYABLE.value
        assert row.published_at is None
        assert row.attempt_count >= 1
        await session.delete(row)
        await session.commit()
    await engine.dispose()
