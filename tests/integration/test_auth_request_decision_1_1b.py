"""Integration tests for Redis rate limiting and auth decision flow (Historia 1.1B)."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cashando.auth.cooldown import AccessCodeCooldownRepository
from cashando.auth.decision import AccessCodeRequestDecisionCode
from cashando.auth.eligibility import EligibilityKind, EligibilityRepository
from cashando.auth.login_attempts import LoginAttemptRecorder
from cashando.auth.request_decision_service import AccessCodeRequestDecisionService
from cashando.config import Settings, get_settings
from cashando.infrastructure.clock import FixedClock
from cashando.infrastructure.rate_limit import RedisRateLimiter
from cashando.infrastructure.redis_keys import email_rate_limit_key, ip_rate_limit_key
from cashando.models.entities import (
    AccessCode,
    AuditEvent,
    LoginAttempt,
    Notification,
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
    UserStatus,
)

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
async def async_session(settings: Settings):
    # Keep URL as configured in Compose (psycopg async works in this stack).
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        yield session
        await session.rollback()
    await engine.dispose()


async def _flush_rate_keys(redis: Redis, email: str, ip: str) -> None:
    await redis.delete(email_rate_limit_key(email), ip_rate_limit_key(ip))


@pytest.mark.asyncio
async def test_redis_email_limit_10_per_hour(redis_client: Redis, settings: Settings) -> None:
    email = f"rl-email-{uuid.uuid4().hex}@example.test"
    ip = "203.0.113.50"
    await _flush_rate_keys(redis_client, email, ip)
    limiter = RedisRateLimiter(
        redis_client,
        email_limit=settings.auth_email_rate_limit_per_hour,
        ip_limit=settings.auth_ip_rate_limit_per_hour,
    )
    for i in range(10):
        outcome = await limiter.hit_email(email)
        assert outcome.allowed, i
        assert outcome.used_postgres_fallback is False
    blocked = await limiter.hit_email(email)
    assert blocked.allowed is False
    assert blocked.count == 11
    ttl = await redis_client.ttl(email_rate_limit_key(email))
    assert ttl > 0
    key = email_rate_limit_key(email)
    assert email not in key
    await _flush_rate_keys(redis_client, email, ip)


@pytest.mark.asyncio
async def test_redis_ip_limit_30_per_hour(redis_client: Redis, settings: Settings) -> None:
    email = f"rl-ip-{uuid.uuid4().hex}@example.test"
    ip = "198.51.100.77"
    await _flush_rate_keys(redis_client, email, ip)
    limiter = RedisRateLimiter(
        redis_client,
        email_limit=settings.auth_email_rate_limit_per_hour,
        ip_limit=settings.auth_ip_rate_limit_per_hour,
    )
    for _ in range(30):
        assert (await limiter.hit_ip(ip)).allowed
    blocked = await limiter.hit_ip(ip)
    assert blocked.allowed is False
    assert blocked.retry_after_seconds > 0
    await _flush_rate_keys(redis_client, email, ip)


@pytest.mark.asyncio
async def test_redis_incr_concurrency_preserves_ttl(redis_client: Redis, settings: Settings) -> None:
    email = f"rl-conc-{uuid.uuid4().hex}@example.test"
    await redis_client.delete(email_rate_limit_key(email))
    limiter = RedisRateLimiter(
        redis_client,
        email_limit=1000,
        ip_limit=1000,
    )

    async def once() -> int:
        return (await limiter.hit_email(email)).count

    counts = await asyncio.gather(*[once() for _ in range(25)])
    assert sorted(counts) == list(range(1, 26))
    ttl = await redis_client.ttl(email_rate_limit_key(email))
    assert ttl > 0
    await redis_client.delete(email_rate_limit_key(email))


@pytest.mark.asyncio
async def test_eligibility_lookup_and_cooldown_created_at(
    async_session: AsyncSession,
    settings: Settings,
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 15, 0, tzinfo=UTC))
    user = User(id=uuid.uuid4(), status=UserStatus.ACTIVE.value)
    email = UserEmail(
        id=uuid.uuid4(),
        user_id=user.id,
        email_address="Eligible.User@Example.TEST",
        normalized_address=f"eligible-{uuid.uuid4().hex}@example.test",
        email_type=EmailType.PRIMARY.value,
        status=EmailStatus.VERIFIED.value,
        verified_at=clock.now(),
    )
    async_session.add_all([user, email])
    await async_session.flush()

    repo = EligibilityRepository(async_session)
    found = await repo.resolve_primary_login_email(email.normalized_address)
    assert found.kind is EligibilityKind.ELIGIBLE
    assert found.user_email_id == email.id

    # Recent INVALIDATED code still triggers cooldown via created_at.
    code = AccessCode(
        id=uuid.uuid4(),
        user_id=user.id,
        user_email_id=email.id,
        purpose=AccessCodePurpose.LOGIN.value,
        code_hash="hmac-sha256$1$deadbeef",
        status=AccessCodeStatus.INVALIDATED.value,
        expires_at=clock.now() + timedelta(minutes=10),
        sent_at=None,
        invalidated_at=clock.now(),
    )
    async_session.add(code)
    await async_session.flush()
    # Force created_at for deterministic cooldown (TimestampMixin server default).
    await async_session.execute(
        text("UPDATE access_codes SET created_at = :ts WHERE id = :id"),
        {"ts": clock.now() - timedelta(seconds=10), "id": code.id},
    )
    await async_session.flush()

    cooldown_repo = AccessCodeCooldownRepository(
        async_session, clock, settings.auth_code_resend_seconds
    )
    status = await cooldown_repo.check_login_cooldown(email.id)
    assert status.active is True

    await async_session.rollback()


@pytest.mark.asyncio
async def test_decision_service_records_login_attempt_without_side_entities(
    async_session: AsyncSession,
    redis_client: Redis,
    settings: Settings,
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 16, 0, tzinfo=UTC))
    normalized = f"decision-{uuid.uuid4().hex}@example.test"
    ip = "203.0.113.200"
    await _flush_rate_keys(redis_client, normalized, ip)

    user = User(id=uuid.uuid4(), status=UserStatus.ACTIVE.value)
    email = UserEmail(
        id=uuid.uuid4(),
        user_id=user.id,
        email_address=normalized,
        normalized_address=normalized,
        email_type=EmailType.PRIMARY.value,
        status=EmailStatus.VERIFIED.value,
        verified_at=clock.now(),
    )
    async_session.add_all([user, email])
    await async_session.flush()

    before_codes = (
        await async_session.execute(select(func.count()).select_from(AccessCode))
    ).scalar_one()
    before_notif = (
        await async_session.execute(select(func.count()).select_from(Notification))
    ).scalar_one()
    before_outbox = (
        await async_session.execute(select(func.count()).select_from(OutboxEvent))
    ).scalar_one()
    before_sessions = (
        await async_session.execute(select(func.count()).select_from(AuthSession))
    ).scalar_one()
    before_audit = (
        await async_session.execute(select(func.count()).select_from(AuditEvent))
    ).scalar_one()

    limiter = RedisRateLimiter(
        redis_client,
        email_limit=settings.auth_email_rate_limit_per_hour,
        ip_limit=settings.auth_ip_rate_limit_per_hour,
        session=async_session,
        clock=clock,
    )
    service = AccessCodeRequestDecisionService(
        settings=settings,
        eligibility=EligibilityRepository(async_session),
        cooldown=AccessCodeCooldownRepository(
            async_session, clock, settings.auth_code_resend_seconds
        ),
        rate_limiter=limiter,
        login_attempts=LoginAttemptRecorder(async_session, clock),
        clock=clock,
    )
    decision = await service.analyze(normalized_email=normalized, client_ip=ip)
    assert decision.code is AccessCodeRequestDecisionCode.ALLOWED

    attempts = (
        await async_session.execute(
            select(LoginAttempt).where(LoginAttempt.email_address_normalized == normalized)
        )
    ).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].ip_address == ip
    assert attempts[0].user_id == user.id
    assert attempts[0].failure_reason is None

    after_codes = (
        await async_session.execute(select(func.count()).select_from(AccessCode))
    ).scalar_one()
    after_notif = (
        await async_session.execute(select(func.count()).select_from(Notification))
    ).scalar_one()
    after_outbox = (
        await async_session.execute(select(func.count()).select_from(OutboxEvent))
    ).scalar_one()
    after_sessions = (
        await async_session.execute(select(func.count()).select_from(AuthSession))
    ).scalar_one()
    after_audit = (
        await async_session.execute(select(func.count()).select_from(AuditEvent))
    ).scalar_one()
    assert after_codes == before_codes
    assert after_notif == before_notif
    assert after_outbox == before_outbox
    assert after_sessions == before_sessions
    assert after_audit == before_audit

    await async_session.rollback()
    await _flush_rate_keys(redis_client, normalized, ip)


@pytest.mark.asyncio
async def test_unknown_email_login_attempt_without_audit(
    async_session: AsyncSession,
    redis_client: Redis,
    settings: Settings,
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 17, 0, tzinfo=UTC))
    normalized = f"missing-{uuid.uuid4().hex}@example.test"
    ip = "203.0.113.201"
    await _flush_rate_keys(redis_client, normalized, ip)
    before_audit = (
        await async_session.execute(select(func.count()).select_from(AuditEvent))
    ).scalar_one()

    limiter = RedisRateLimiter(
        redis_client,
        email_limit=settings.auth_email_rate_limit_per_hour,
        ip_limit=settings.auth_ip_rate_limit_per_hour,
        session=async_session,
        clock=clock,
    )
    service = AccessCodeRequestDecisionService(
        settings=settings,
        eligibility=EligibilityRepository(async_session),
        cooldown=AccessCodeCooldownRepository(
            async_session, clock, settings.auth_code_resend_seconds
        ),
        rate_limiter=limiter,
        login_attempts=LoginAttemptRecorder(async_session, clock),
        clock=clock,
    )
    decision = await service.analyze(normalized_email=normalized, client_ip=ip)
    assert decision.code is AccessCodeRequestDecisionCode.UNKNOWN_EMAIL
    attempt = (
        await async_session.execute(
            select(LoginAttempt).where(LoginAttempt.email_address_normalized == normalized)
        )
    ).scalar_one()
    assert attempt.failure_reason == "unknown_email"
    after_audit = (
        await async_session.execute(select(func.count()).select_from(AuditEvent))
    ).scalar_one()
    assert after_audit == before_audit
    await async_session.rollback()
    await _flush_rate_keys(redis_client, normalized, ip)


@pytest.mark.asyncio
async def test_postgres_fallback_when_redis_unavailable(
    async_session: AsyncSession,
    settings: Settings,
) -> None:
    clock = FixedClock(datetime(2026, 8, 2, 18, 0, tzinfo=UTC))
    normalized = f"fallback-{uuid.uuid4().hex}@example.test"
    ip = "203.0.113.202"

    # Seed 10 attempts in-window so the next projected hit is blocked.
    for _ in range(10):
        async_session.add(
            LoginAttempt(
                id=uuid.uuid4(),
                email_address_normalized=normalized,
                user_id=None,
                ip_address=ip,
                result="CODE_REQUESTED",
                failure_reason=None,
                attempted_at=clock.now() - timedelta(minutes=5),
            )
        )
    await async_session.flush()

    class BrokenRedis:
        def register_script(self, script: str):
            async def _boom(*args, **kwargs):
                raise ConnectionError("redis down")

            return _boom

    limiter = RedisRateLimiter(
        BrokenRedis(),  # type: ignore[arg-type]
        email_limit=settings.auth_email_rate_limit_per_hour,
        ip_limit=settings.auth_ip_rate_limit_per_hour,
        session=async_session,
        clock=clock,
    )
    outcome = await limiter.hit_email(normalized)
    assert outcome.used_postgres_fallback is True
    assert outcome.allowed is False
    await async_session.rollback()
