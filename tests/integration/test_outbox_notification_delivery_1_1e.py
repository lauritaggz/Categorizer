"""End-to-end integration: endpoint → outbox → Celery worker → dev mailbox (1.1E)."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cashando.config import Settings, get_settings
from cashando.infrastructure.redis_keys import (
    email_rate_limit_key,
    ip_rate_limit_key,
    otp_ephemeral_key,
)
from cashando.models.entities import (
    AccessCode,
    Notification,
    NotificationAttempt,
    OutboxEvent,
    Session as AuthSession,
    User,
    UserEmail,
)
from cashando.models.enums import (
    AccessCodeStatus,
    EmailStatus,
    EmailType,
    NotificationStatus,
    OutboxStatus,
    UserStatus,
)
from cashando.security.otp import verify_access_code
from services.api.app.deps import get_canonical_client_ip
from services.api.app.main import app
from services.worker.app.tasks import dispatch_outbox, send_notification

PATH = "/api/v1/auth/access-codes"


@pytest.fixture(scope="module")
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


@pytest.fixture
def api_client():
    app.dependency_overrides[get_canonical_client_ip] = lambda: "203.0.113.88"
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_full_delivery_via_celery_worker(
    api_client: TestClient,
    engine,
    redis_client: Redis,
    settings: Settings,
) -> None:
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        user = User(id=uuid.uuid4(), status=UserStatus.ACTIVE.value)
        email = UserEmail(
            id=uuid.uuid4(),
            user_id=user.id,
            email_address=f"E2E.{uuid.uuid4().hex}@Example.COM",
            normalized_address=f"e2e-{uuid.uuid4().hex}@example.com",
            email_type=EmailType.PRIMARY.value,
            status=EmailStatus.VERIFIED.value,
        )
        session.add_all([user, email])
        await session.commit()
        user_id = user.id
        normalized = email.normalized_address

    await redis_client.delete(
        email_rate_limit_key(normalized),
        ip_rate_limit_key("203.0.113.88"),
    )
    mailbox = Path(settings.dev_mailbox_path)
    mailbox.mkdir(parents=True, exist_ok=True)
    before_files = set(mailbox.glob("*.txt")) if mailbox.exists() else set()

    response = api_client.post(PATH, json={"email": normalized})
    assert response.status_code == 202

    async with factory() as session:
        access = (
            await session.execute(
                select(AccessCode).where(
                    AccessCode.user_id == user_id,
                    AccessCode.status == AccessCodeStatus.ACTIVE.value,
                )
            )
        ).scalar_one()
        access_code_id = access.id
        assert access.sent_at is None
        assert await redis_client.get(otp_ephemeral_key(access_code_id)) is not None

        notification = (
            await session.execute(
                select(Notification).where(Notification.user_id == user_id)
            )
        ).scalar_one()
        assert notification.status == NotificationStatus.PENDING.value

        outbox = (
            await session.execute(
                select(OutboxEvent).where(OutboxEvent.aggregate_id == notification.id)
            )
        ).scalar_one()
        assert outbox.status == OutboxStatus.PENDING.value
        outbox_id = outbox.id

    # Publish via dispatcher on the real worker (queues send_notification with IDs only).
    dispatch_result = dispatch_outbox.delay().get(timeout=60)
    assert dispatch_result["published"] >= 1

    # Wait for worker to accept the notification (Beat/worker may also process).
    accepted = False
    for _ in range(40):
        async with factory() as session:
            notification = (
                await session.execute(
                    select(Notification).where(Notification.user_id == user_id)
                )
            ).scalar_one()
            access = (
                await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
            ).scalar_one()
            if (
                notification.status == NotificationStatus.ACCEPTED.value
                and access.sent_at is not None
            ):
                accepted = True
                break
        # Nudge worker if dispatch published but consumer lagged.
        send_notification.delay(str(outbox_id))
        await asyncio.sleep(0.5)
    assert accepted, "notification was not accepted by worker in time"

    # Explicit duplicate invocation against the live worker.
    dup = send_notification.delay(str(outbox_id)).get(timeout=60)
    assert dup["status"] in {"accepted", "already_delivered"}

    async with factory() as session:
        notification = (
            await session.execute(select(Notification).where(Notification.user_id == user_id))
        ).scalar_one()
        access = (
            await session.execute(select(AccessCode).where(AccessCode.id == access_code_id))
        ).scalar_one()
        outbox = (
            await session.execute(select(OutboxEvent).where(OutboxEvent.id == outbox_id))
        ).scalar_one()
        attempts = (
            await session.execute(
                select(NotificationAttempt).where(
                    NotificationAttempt.notification_id == notification.id
                )
            )
        ).scalars().all()
        sessions = (
            await session.execute(
                select(func.count()).select_from(AuthSession).where(AuthSession.user_id == user_id)
            )
        ).scalar_one()

        assert notification.status == NotificationStatus.ACCEPTED.value
        assert notification.sent_at is not None
        assert access.sent_at is not None
        assert outbox.status == OutboxStatus.PUBLISHED.value
        assert len(attempts) >= 1
        assert sessions == 0
        assert await redis_client.get(otp_ephemeral_key(access_code_id)) is None

        after_files = set(mailbox.glob("*.txt"))
        new_files = after_files - before_files
        assert new_files, "expected a development mailbox file"
        content = next(iter(new_files)).read_text(encoding="utf-8")
        # Extract OTP from delivered body
        otp_line = [line for line in content.splitlines() if line.startswith("Código: ")]
        assert otp_line
        otp = otp_line[0].split(" ", 1)[1].strip()
        assert len(otp) == 6 and otp.isdigit()
        assert otp not in next(iter(new_files)).name
        assert verify_access_code(
            code=otp,
            access_code_id=access_code_id,
            purpose=access.purpose,
            stored_hash=access.code_hash,
            peppers_by_version={
                settings.otp_pepper_version: settings.otp_pepper.get_secret_value()
            },
        )

        # Duplicate must not create another mailbox file.
        files_after_dup = set(mailbox.glob("*.txt")) - before_files
        assert len(files_after_dup) == len(new_files)

        # Cleanup user (cascades)
        user = (await session.execute(select(User).where(User.id == user_id))).scalar_one()
        await session.delete(user)
        await session.commit()

    await redis_client.delete(
        email_rate_limit_key(normalized),
        ip_rate_limit_key("203.0.113.88"),
        otp_ephemeral_key(access_code_id),
    )
