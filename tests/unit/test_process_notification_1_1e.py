"""Unit/integration-style tests for ProcessOutboxNotificationService (1.1E)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cashando.auth.otp_ephemeral_store import RedisEphemeralOtpStore
from cashando.auth.persist_access_code_request import (
    ENTITY_TYPE_ACCESS_CODE,
    NOTIFICATION_TYPE_ACCESS_CODE,
    OUTBOX_EVENT_TYPE,
)
from cashando.config import Settings, get_settings
from cashando.infrastructure.clock import FixedClock
from cashando.infrastructure.redis_keys import otp_ephemeral_key
from cashando.models.entities import (
    AccessCode,
    Notification,
    NotificationAttempt,
    OutboxEvent,
    User,
    UserEmail,
)
from cashando.models.enums import (
    AccessCodePurpose,
    AccessCodeStatus,
    EmailStatus,
    EmailType,
    NotificationAttemptStatus,
    NotificationStatus,
    OutboxStatus,
    Priority,
    UserStatus,
)
from cashando.notifications.memory_sender import InMemoryNotificationSender
from cashando.notifications.process_access_code import ProcessOutboxNotificationService
from cashando.notifications.sender import SendOutcomeCode, SendResult
from cashando.security.otp import hash_access_code


@pytest.fixture
def settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()


@pytest_asyncio.fixture
async def redis_client(settings: Settings):
    client = Redis.from_url(settings.redis_url, decode_responses=True)
    await client.ping()
    yield client
    await client.aclose()


@pytest_asyncio.fixture
async def engine(settings: Settings):
    eng = create_async_engine(settings.database_url, pool_pre_ping=True)
    yield eng
    await eng.dispose()


async def _seed_ready(
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    *,
    clock: FixedClock,
    otp: str = "424242",
    status: str = AccessCodeStatus.ACTIVE.value,
    sent_at: datetime | None = None,
    expires_at: datetime | None = None,
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    user = User(id=uuid.uuid4(), status=UserStatus.ACTIVE.value)
    email = UserEmail(
        id=uuid.uuid4(),
        user_id=user.id,
        email_address=f"notify-{uuid.uuid4().hex}@example.com",
        normalized_address=f"notify-{uuid.uuid4().hex}@example.com",
        email_type=EmailType.PRIMARY.value,
        status=EmailStatus.VERIFIED.value,
        verified_at=clock.now(),
    )
    access_code_id = uuid.uuid4()
    notification_id = uuid.uuid4()
    outbox_id = uuid.uuid4()
    code_hash = hash_access_code(
        code=otp,
        access_code_id=access_code_id,
        purpose=AccessCodePurpose.LOGIN.value,
        pepper=settings.otp_pepper.get_secret_value(),
        pepper_version=settings.otp_pepper_version,
    )
    access = AccessCode(
        id=access_code_id,
        user_id=user.id,
        user_email_id=email.id,
        purpose=AccessCodePurpose.LOGIN.value,
        code_hash=code_hash,
        status=status,
        expires_at=expires_at or (clock.now() + timedelta(minutes=10)),
        sent_at=sent_at,
        created_at=clock.now(),
        updated_at=clock.now(),
    )
    notification = Notification(
        id=notification_id,
        user_id=user.id,
        notification_type=NOTIFICATION_TYPE_ACCESS_CODE,
        priority=Priority.HIGH.value,
        recipient_user_email_id=email.id,
        related_entity_type=ENTITY_TYPE_ACCESS_CODE,
        related_entity_id=access_code_id,
        template_version="access_code.login.v1",
        content_data={"purpose": "LOGIN", "expires_in_minutes": 10},
        status=NotificationStatus.PENDING.value,
        scheduled_at=clock.now(),
    )
    outbox = OutboxEvent(
        id=outbox_id,
        event_type=OUTBOX_EVENT_TYPE,
        aggregate_type="notification",
        aggregate_id=notification_id,
        payload_safe={
            "notification_id": str(notification_id),
            "access_code_id": str(access_code_id),
        },
        status=OutboxStatus.PUBLISHED.value,
        available_at=clock.now(),
        published_at=clock.now(),
    )
    session.add_all([user, email])
    await session.flush()
    session.add_all([access, notification, outbox])
    await session.commit()
    store = RedisEphemeralOtpStore(redis)
    await store.set_nx(access_code_id, otp, 600)
    return outbox_id, notification_id, access_code_id


async def _cleanup(session: AsyncSession, redis: Redis, access_code_id: uuid.UUID, user_id: uuid.UUID) -> None:
    await redis.delete(otp_ephemeral_key(access_code_id))
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user:
        await session.delete(user)
        await session.commit()


@pytest.mark.asyncio
async def test_accepted_updates_states_and_deletes_otp(
    engine, redis_client: Redis, settings: Settings
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 23, 20, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        outbox_id, notification_id, access_code_id = await _seed_ready(
            session, redis_client, settings, clock=clock
        )
        user_id = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one().user_id

    sender = InMemoryNotificationSender()
    async with factory() as session:
        service = ProcessOutboxNotificationService(
            session=session,
            redis=redis_client,
            settings=settings,
            sender=sender,
            clock=clock,
        )
        result = await service.execute(outbox_id)
        assert result.status == "accepted"

    assert len(sender.messages) == 1
    assert "424242" in sender.messages[0].body
    assert await redis_client.get(otp_ephemeral_key(access_code_id)) is None

    async with factory() as session:
        notification = (
            await session.execute(select(Notification).where(Notification.id == notification_id))
        ).scalar_one()
        assert notification.status == NotificationStatus.ACCEPTED.value
        assert notification.sent_at is not None
        access = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one()
        assert access.sent_at is not None
        attempts = (
            await session.execute(
                select(NotificationAttempt).where(
                    NotificationAttempt.notification_id == notification_id
                )
            )
        ).scalars().all()
        assert len(attempts) == 1
        assert attempts[0].status == NotificationAttemptStatus.ACCEPTED.value
        assert "424242" not in (attempts[0].failure_code or "")
        await _cleanup(session, redis_client, access_code_id, user_id)


@pytest.mark.asyncio
async def test_duplicate_does_not_resend(engine, redis_client: Redis, settings: Settings) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 23, 25, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    sender = InMemoryNotificationSender()
    async with factory() as session:
        outbox_id, _, access_code_id = await _seed_ready(
            session, redis_client, settings, clock=clock
        )
        user_id = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one().user_id

    async with factory() as session:
        service = ProcessOutboxNotificationService(
            session=session, redis=redis_client, settings=settings, sender=sender, clock=clock
        )
        assert (await service.execute(outbox_id)).status == "accepted"

    async with factory() as session:
        service = ProcessOutboxNotificationService(
            session=session, redis=redis_client, settings=settings, sender=sender, clock=clock
        )
        result = await service.execute(outbox_id)
        assert result.status == "already_delivered"
    assert len(sender.messages) == 1

    async with factory() as session:
        await _cleanup(session, redis_client, access_code_id, user_id)


@pytest.mark.asyncio
async def test_expired_code_no_send(engine, redis_client: Redis, settings: Settings) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 23, 30, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    sender = InMemoryNotificationSender()
    async with factory() as session:
        outbox_id, _, access_code_id = await _seed_ready(
            session,
            redis_client,
            settings,
            clock=clock,
            expires_at=clock.now() - timedelta(seconds=1),
        )
        user_id = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one().user_id

    async with factory() as session:
        service = ProcessOutboxNotificationService(
            session=session, redis=redis_client, settings=settings, sender=sender, clock=clock
        )
        result = await service.execute(outbox_id)
        assert result.status == "access_code_expired"
    assert sender.messages == []
    assert await redis_client.get(otp_ephemeral_key(access_code_id)) is None

    async with factory() as session:
        await _cleanup(session, redis_client, access_code_id, user_id)


@pytest.mark.asyncio
async def test_invalidated_code_no_send(engine, redis_client: Redis, settings: Settings) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 23, 35, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    sender = InMemoryNotificationSender()
    async with factory() as session:
        outbox_id, _, access_code_id = await _seed_ready(
            session,
            redis_client,
            settings,
            clock=clock,
            status=AccessCodeStatus.INVALIDATED.value,
        )
        user_id = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one().user_id

    async with factory() as session:
        service = ProcessOutboxNotificationService(
            session=session, redis=redis_client, settings=settings, sender=sender, clock=clock
        )
        result = await service.execute(outbox_id)
        assert result.status == "access_code_not_active"
    assert sender.messages == []

    async with factory() as session:
        await _cleanup(session, redis_client, access_code_id, user_id)


@pytest.mark.asyncio
async def test_hmac_mismatch_invalidates(engine, redis_client: Redis, settings: Settings) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 23, 40, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    sender = InMemoryNotificationSender()
    async with factory() as session:
        outbox_id, _, access_code_id = await _seed_ready(
            session, redis_client, settings, clock=clock, otp="111111"
        )
        user_id = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one().user_id
        # Corrupt OTP in Redis
        await redis_client.set(otp_ephemeral_key(access_code_id), "999999")

    async with factory() as session:
        service = ProcessOutboxNotificationService(
            session=session, redis=redis_client, settings=settings, sender=sender, clock=clock
        )
        result = await service.execute(outbox_id)
        assert result.status == "otp_hmac_mismatch"
    assert sender.messages == []
    assert await redis_client.get(otp_ephemeral_key(access_code_id)) is None

    async with factory() as session:
        access = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one()
        assert access.status == AccessCodeStatus.INVALIDATED.value
        await _cleanup(session, redis_client, access_code_id, user_id)


@pytest.mark.asyncio
async def test_temporary_failure_keeps_otp(engine, redis_client: Redis, settings: Settings) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 23, 45, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    sender = InMemoryNotificationSender(
        next_result=SendResult(
            code=SendOutcomeCode.TEMPORARY_FAILURE,
            failure_code="dev_temp",
            retryable=True,
            occurred_at=clock.now(),
        )
    )
    async with factory() as session:
        outbox_id, notification_id, access_code_id = await _seed_ready(
            session, redis_client, settings, clock=clock
        )
        user_id = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one().user_id

    async with factory() as session:
        service = ProcessOutboxNotificationService(
            session=session, redis=redis_client, settings=settings, sender=sender, clock=clock
        )
        result = await service.execute(outbox_id)
        assert result.status == "temporary_failure"
        assert result.should_retry is True

    assert await redis_client.get(otp_ephemeral_key(access_code_id)) == "424242"
    async with factory() as session:
        access = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one()
        assert access.sent_at is None
        notification = (
            await session.execute(select(Notification).where(Notification.id == notification_id))
        ).scalar_one()
        assert notification.status == NotificationStatus.TEMPORARY_FAILURE.value
        await _cleanup(session, redis_client, access_code_id, user_id)


@pytest.mark.asyncio
async def test_permanent_failure_invalidates_and_deletes_otp(
    engine, redis_client: Redis, settings: Settings
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 23, 50, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    sender = InMemoryNotificationSender(
        next_result=SendResult(
            code=SendOutcomeCode.PERMANENT_FAILURE,
            failure_code="blocked",
            retryable=False,
            occurred_at=clock.now(),
        )
    )
    async with factory() as session:
        outbox_id, _, access_code_id = await _seed_ready(
            session, redis_client, settings, clock=clock
        )
        user_id = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one().user_id

    async with factory() as session:
        service = ProcessOutboxNotificationService(
            session=session, redis=redis_client, settings=settings, sender=sender, clock=clock
        )
        result = await service.execute(outbox_id)
        assert result.status == "permanent_failure"

    assert await redis_client.get(otp_ephemeral_key(access_code_id)) is None
    async with factory() as session:
        access = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one()
        assert access.status == AccessCodeStatus.INVALIDATED.value
        await _cleanup(session, redis_client, access_code_id, user_id)


@pytest.mark.asyncio
async def test_otp_missing(engine, redis_client: Redis, settings: Settings) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 23, 55, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    sender = InMemoryNotificationSender()
    async with factory() as session:
        outbox_id, _, access_code_id = await _seed_ready(
            session, redis_client, settings, clock=clock
        )
        user_id = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one().user_id
        await redis_client.delete(otp_ephemeral_key(access_code_id))

    async with factory() as session:
        service = ProcessOutboxNotificationService(
            session=session, redis=redis_client, settings=settings, sender=sender, clock=clock
        )
        result = await service.execute(outbox_id)
        assert result.status == "otp_missing"
    assert sender.messages == []

    async with factory() as session:
        await _cleanup(session, redis_client, access_code_id, user_id)


def test_celery_task_signature_uses_outbox_id_only() -> None:
    from pathlib import Path

    import services.worker.app.tasks as tasks_mod

    source = Path(tasks_mod.__file__).read_text(encoding="utf-8")
    assert "def send_notification(self, outbox_event_id: str)" in source
    assert "otp" not in source.lower().split("send_notification")[1].split("def ")[0]
