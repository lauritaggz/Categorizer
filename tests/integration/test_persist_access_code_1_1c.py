"""Integration tests for transactional OTP persistence (Historia 1.1C).

Requires PostgreSQL and Redis from Compose. Synthetic data only.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cashando.auth.decision import AccessCodeRequestDecision, AccessCodeRequestDecisionCode
from cashando.auth.otp_ephemeral_store import RedisEphemeralOtpStore
from cashando.auth.persist_access_code_request import (
    NOTIFICATION_TEMPLATE_ID,
    PersistAccessCodeRequestService,
)
from cashando.auth.persist_result import PersistAccessCodeResultCode
from cashando.config import Settings, get_settings
from cashando.infrastructure.clock import FixedClock
from cashando.infrastructure.redis_keys import otp_ephemeral_key
from cashando.models.entities import (
    AccessCode,
    AuditEvent,
    LoginAttempt,
    Notification,
    NotificationAttempt,
    OutboxEvent,
    Session as AuthSession,
    User,
    UserEmail,
)
from cashando.models.enums import (
    AccessCodePurpose,
    AccessCodeStatus,
    EmailStatus,
    EmailType,
    NotificationStatus,
    OutboxStatus,
    UserStatus,
)
from cashando.security.otp import verify_access_code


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


@pytest_asyncio.fixture
async def async_session(engine):
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        yield session
        if session.in_transaction():
            await session.rollback()


async def _seed_eligible_user(session: AsyncSession, clock: FixedClock) -> tuple[User, UserEmail]:
    user = User(id=uuid.uuid4(), status=UserStatus.ACTIVE.value)
    email = UserEmail(
        id=uuid.uuid4(),
        user_id=user.id,
        email_address=f"Persist.User.{uuid.uuid4().hex}@Example.TEST",
        normalized_address=f"persist-{uuid.uuid4().hex}@example.test",
        email_type=EmailType.PRIMARY.value,
        status=EmailStatus.VERIFIED.value,
        verified_at=clock.now(),
    )
    session.add_all([user, email])
    await session.flush()
    return user, email


def _allowed(user: User, email: UserEmail) -> AccessCodeRequestDecision:
    return AccessCodeRequestDecision(
        code=AccessCodeRequestDecisionCode.ALLOWED,
        user_id=user.id,
        user_email_id=email.id,
    )


@pytest.mark.asyncio
async def test_allowed_creates_entities_and_redis_otp(
    async_session: AsyncSession,
    redis_client: Redis,
    settings: Settings,
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 19, 0, tzinfo=UTC))
    user, email = await _seed_eligible_user(async_session, clock)
    otp_store = RedisEphemeralOtpStore(redis_client)
    fixed_otp = "042189"

    service = PersistAccessCodeRequestService(
        session=async_session,
        settings=settings,
        otp_store=otp_store,
        clock=clock,
        otp_generator=lambda: fixed_otp,
    )
    result = await service.execute(decision=_allowed(user, email), canonical_ip="203.0.113.9")
    assert result.code is PersistAccessCodeResultCode.CREATED
    assert result.access_code_id is not None
    assert result.notification_id is not None
    assert result.expires_at == clock.now() + timedelta(seconds=600)
    assert "042189" not in repr(result)

    access_code = (
        await async_session.execute(select(AccessCode).where(AccessCode.id == result.access_code_id))
    ).scalar_one()
    assert access_code.status == AccessCodeStatus.ACTIVE.value
    assert access_code.sent_at is None
    assert access_code.max_attempts == 5
    assert access_code.attempt_count == 0
    assert access_code.code_hash.startswith("hmac-sha256$")
    assert fixed_otp not in access_code.code_hash
    assert abs((access_code.expires_at - clock.now()).total_seconds() - 600) < 1

    notification = (
        await async_session.execute(
            select(Notification).where(Notification.id == result.notification_id)
        )
    ).scalar_one()
    assert notification.status == NotificationStatus.PENDING.value
    assert notification.notification_type == "ACCESS_CODE"
    assert notification.related_entity_id == result.access_code_id
    content = notification.content_data
    assert isinstance(content, dict)
    assert content["purpose"] == AccessCodePurpose.LOGIN.value
    assert content["expires_in_minutes"] == 10
    assert content["template_id"] == NOTIFICATION_TEMPLATE_ID
    assert fixed_otp not in str(content)
    assert email.normalized_address not in str(content)
    assert access_code.code_hash not in str(content)

    outbox = (
        await async_session.execute(
            select(OutboxEvent).where(OutboxEvent.id == result.outbox_event_id)
        )
    ).scalar_one()
    assert outbox.status == OutboxStatus.PENDING.value
    assert outbox.published_at is None
    assert outbox.event_type == "notification.send"
    assert outbox.payload_safe == {
        "notification_id": str(result.notification_id),
        "access_code_id": str(result.access_code_id),
    }

    audit = (
        await async_session.execute(
            select(AuditEvent).where(
                AuditEvent.entity_id == result.access_code_id,
                AuditEvent.event_type == "ACCESS_CODE_REQUESTED",
            )
        )
    ).scalar_one()
    assert audit.result == "SUCCESS"
    assert fixed_otp not in str(audit.metadata_safe)
    assert access_code.code_hash not in str(audit.metadata_safe)
    assert email.normalized_address not in str(audit.metadata_safe)

    key = otp_ephemeral_key(result.access_code_id)
    stored_otp = await redis_client.get(key)
    assert stored_otp == fixed_otp
    ttl = await redis_client.ttl(key)
    assert 0 < ttl <= 600

    assert verify_access_code(
        code=stored_otp,
        access_code_id=result.access_code_id,
        purpose=AccessCodePurpose.LOGIN.value,
        stored_hash=access_code.code_hash,
        peppers_by_version={settings.otp_pepper_version: settings.otp_pepper.get_secret_value()},
    )

    attempts = (
        await async_session.execute(
            select(func.count()).select_from(NotificationAttempt).where(
                NotificationAttempt.notification_id == result.notification_id
            )
        )
    ).scalar_one()
    assert attempts == 0

    sessions = (
        await async_session.execute(
            select(func.count()).select_from(AuthSession).where(AuthSession.user_id == user.id)
        )
    ).scalar_one()
    assert sessions == 0

    # 1.1C does not insert LoginAttempt (owned by 1.1B for ALLOWED).
    login_rows = (
        await async_session.execute(
            select(func.count()).select_from(LoginAttempt).where(LoginAttempt.user_id == user.id)
        )
    ).scalar_one()
    assert login_rows == 0

    await redis_client.delete(key)
    # Cleanup: delete outbox/audit, then user (CASCADE emails/codes/notifications).
    await async_session.delete(audit)
    await async_session.delete(outbox)
    user_row = (await async_session.execute(select(User).where(User.id == user.id))).scalar_one()
    await async_session.delete(user_row)
    await async_session.commit()


@pytest.mark.asyncio
async def test_second_request_invalidates_previous_active(
    engine,
    redis_client: Redis,
    settings: Settings,
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 19, 30, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with factory() as session:
        user, email = await _seed_eligible_user(session, clock)
        await session.commit()
        user_id, email_id = user.id, email.id

    otp_a = "111111"
    otp_b = "222222"
    ids: list[uuid.UUID] = []

    async with factory() as session:
        service = PersistAccessCodeRequestService(
            session=session,
            settings=settings,
            otp_store=RedisEphemeralOtpStore(redis_client),
            clock=clock,
            otp_generator=lambda: otp_a,
        )
        first = await service.execute(
            decision=AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.ALLOWED,
                user_id=user_id,
                user_email_id=email_id,
            )
        )
        assert first.code is PersistAccessCodeResultCode.CREATED
        assert first.access_code_id is not None
        ids.append(first.access_code_id)

    async with factory() as session:
        service = PersistAccessCodeRequestService(
            session=session,
            settings=settings,
            otp_store=RedisEphemeralOtpStore(redis_client),
            clock=FixedClock(clock.now() + timedelta(seconds=90)),
            otp_generator=lambda: otp_b,
        )
        second = await service.execute(
            decision=AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.ALLOWED,
                user_id=user_id,
                user_email_id=email_id,
            )
        )
        assert second.code is PersistAccessCodeResultCode.CREATED
        assert second.access_code_id is not None
        ids.append(second.access_code_id)

    async with factory() as session:
        active = (
            await session.execute(
                select(AccessCode).where(
                    AccessCode.user_email_id == email_id,
                    AccessCode.purpose == AccessCodePurpose.LOGIN.value,
                    AccessCode.status == AccessCodeStatus.ACTIVE.value,
                )
            )
        ).scalars().all()
        assert len(active) == 1
        assert active[0].id == ids[1]

        previous = (
            await session.execute(select(AccessCode).where(AccessCode.id == ids[0]))
        ).scalar_one()
        assert previous.status == AccessCodeStatus.INVALIDATED.value
        assert previous.invalidated_at is not None

        # Cleanup
        notif_ids = [
            row.id
            for row in (
                await session.execute(select(Notification).where(Notification.user_id == user_id))
            ).scalars()
        ]
        for row in (
            await session.execute(select(AuditEvent).where(AuditEvent.user_id == user_id))
        ).scalars():
            await session.delete(row)
        if notif_ids:
            for row in (
                await session.execute(
                    select(OutboxEvent).where(OutboxEvent.aggregate_id.in_(notif_ids))
                )
            ).scalars():
                await session.delete(row)
        user_row = (await session.execute(select(User).where(User.id == user_id))).scalar_one()
        await session.delete(user_row)
        await session.commit()

    await redis_client.delete(*(otp_ephemeral_key(i) for i in ids))


@pytest.mark.asyncio
async def test_concurrent_requests_keep_single_active(
    engine,
    redis_client: Redis,
    settings: Settings,
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 20, 0, tzinfo=UTC))
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with factory() as session:
        user, email = await _seed_eligible_user(session, clock)
        await session.commit()
        user_id, email_id = user.id, email.id

    async def once(nonce: str) -> PersistAccessCodeResultCode:
        async with factory() as session:
            service = PersistAccessCodeRequestService(
                session=session,
                settings=settings,
                otp_store=RedisEphemeralOtpStore(redis_client),
                clock=clock,
                otp_generator=lambda n=nonce: f"{int(n) % 1000000:06d}",
            )
            result = await service.execute(
                decision=AccessCodeRequestDecision(
                    code=AccessCodeRequestDecisionCode.ALLOWED,
                    user_id=user_id,
                    user_email_id=email_id,
                )
            )
            return result.code

    codes = await asyncio.gather(*[once(str(i)) for i in range(8)])
    assert PersistAccessCodeResultCode.CREATED in codes
    # All outcomes must be controlled (created or concurrency/redis conflict).
    assert set(codes) <= {
        PersistAccessCodeResultCode.CREATED,
        PersistAccessCodeResultCode.CONCURRENCY_CONFLICT,
        PersistAccessCodeResultCode.REDIS_KEY_EXISTS,
        PersistAccessCodeResultCode.INFRASTRUCTURE_ERROR,
    }

    async with factory() as session:
        active = (
            await session.execute(
                select(func.count()).select_from(AccessCode).where(
                    AccessCode.user_email_id == email_id,
                    AccessCode.purpose == AccessCodePurpose.LOGIN.value,
                    AccessCode.status == AccessCodeStatus.ACTIVE.value,
                )
            )
        ).scalar_one()
        assert active == 1

        active_rows = (
            await session.execute(
                select(AccessCode).where(
                    AccessCode.user_email_id == email_id,
                    AccessCode.status == AccessCodeStatus.ACTIVE.value,
                )
            )
        ).scalars().all()
        # At most one Redis OTP for the active code should exist and match.
        for row in active_rows:
            otp = await redis_client.get(otp_ephemeral_key(row.id))
            assert otp is not None
            assert verify_access_code(
                code=otp,
                access_code_id=row.id,
                purpose=AccessCodePurpose.LOGIN.value,
                stored_hash=row.code_hash,
                peppers_by_version={
                    settings.otp_pepper_version: settings.otp_pepper.get_secret_value()
                },
            )

        # Cleanup
        all_codes = (
            await session.execute(select(AccessCode).where(AccessCode.user_email_id == email_id))
        ).scalars().all()
        notif_ids = [
            row.id
            for row in (
                await session.execute(select(Notification).where(Notification.user_id == user_id))
            ).scalars()
        ]
        for row in all_codes:
            await redis_client.delete(otp_ephemeral_key(row.id))
        for row in (
            await session.execute(select(AuditEvent).where(AuditEvent.user_id == user_id))
        ).scalars():
            await session.delete(row)
        if notif_ids:
            for row in (
                await session.execute(
                    select(OutboxEvent).where(OutboxEvent.aggregate_id.in_(notif_ids))
                )
            ).scalars():
                await session.delete(row)
        user_row = (await session.execute(select(User).where(User.id == user_id))).scalar_one()
        await session.delete(user_row)
        await session.commit()


class _FailingRedisStore:
    async def set_nx(self, access_code_id: uuid.UUID, otp: str, ttl_seconds: int) -> bool:
        raise RedisError("redis unavailable for test")

    async def delete(self, access_code_id: uuid.UUID) -> None:
        return None


@pytest.mark.asyncio
async def test_redis_unavailable_rolls_back_postgres(
    async_session: AsyncSession,
    settings: Settings,
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 21, 0, tzinfo=UTC))
    user, email = await _seed_eligible_user(async_session, clock)
    user_id, email_id = user.id, email.id
    await async_session.commit()

    service = PersistAccessCodeRequestService(
        session=async_session,
        settings=settings,
        otp_store=_FailingRedisStore(),  # type: ignore[arg-type]
        clock=clock,
        otp_generator=lambda: "333333",
    )
    result = await service.execute(
        decision=AccessCodeRequestDecision(
            code=AccessCodeRequestDecisionCode.ALLOWED,
            user_id=user_id,
            user_email_id=email_id,
        )
    )
    assert result.code is PersistAccessCodeResultCode.REDIS_UNAVAILABLE

    codes = (
        await async_session.execute(
            select(func.count()).select_from(AccessCode).where(AccessCode.user_email_id == email_id)
        )
    ).scalar_one()
    assert codes == 0
    notifications = (
        await async_session.execute(
            select(func.count()).select_from(Notification).where(Notification.user_id == user_id)
        )
    ).scalar_one()
    assert notifications == 0
    audits = (
        await async_session.execute(
            select(func.count()).select_from(AuditEvent).where(AuditEvent.user_id == user_id)
        )
    ).scalar_one()
    assert audits == 0

    user_row = (await async_session.execute(select(User).where(User.id == user_id))).scalar_one()
    await async_session.delete(user_row)
    await async_session.commit()


@pytest.mark.asyncio
async def test_commit_failure_after_set_deletes_redis(
    engine,
    redis_client: Redis,
    settings: Settings,
) -> None:
    """Simulate commit failure after SET NX → best-effort Redis DEL."""
    from cashando.auth.otp_ephemeral_store import (
        OtpPostgresCommitError,
        commit_after_otp_set_nx,
    )

    access_code_id = uuid.uuid4()
    key = otp_ephemeral_key(access_code_id)
    await redis_client.delete(key)

    class BoomSession:
        async def commit(self) -> None:
            raise RuntimeError("simulated commit failure")

        async def rollback(self) -> None:
            return None

    store = RedisEphemeralOtpStore(redis_client)
    with pytest.raises(OtpPostgresCommitError):
        await commit_after_otp_set_nx(
            session=BoomSession(),  # type: ignore[arg-type]
            otp_store=store,
            access_code_id=access_code_id,
            otp="555555",
            ttl_seconds=120,
        )
    assert await redis_client.get(key) is None
