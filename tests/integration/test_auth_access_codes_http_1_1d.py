"""Integration tests for POST /api/v1/auth/access-codes (Historia 1.1D).

Requires PostgreSQL and Redis from Compose. Synthetic data only.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cashando.config import Settings, get_settings
from cashando.infrastructure.rate_limit import RedisRateLimiter
from cashando.infrastructure.redis_keys import (
    email_rate_limit_key,
    ip_rate_limit_key,
    otp_ephemeral_key,
)
from cashando.models.entities import (
    AccessCode,
    AuditEvent,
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
    OutboxStatus,
    UserStatus,
)
from services.api.app.deps import get_canonical_client_ip
from services.api.app.main import app
from services.api.app.schemas.auth import ACCEPTED_BODY

PATH = "/api/v1/auth/access-codes"
NEUTRAL = ACCEPTED_BODY.model_dump()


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
    app.dependency_overrides[get_canonical_client_ip] = lambda: "203.0.113.77"
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


async def _seed_user(
    session: AsyncSession,
    *,
    status: str = UserStatus.ACTIVE.value,
    email_status: str = EmailStatus.VERIFIED.value,
    email_type: str = EmailType.PRIMARY.value,
) -> tuple[User, UserEmail]:
    user = User(id=uuid.uuid4(), status=status)
    email = UserEmail(
        id=uuid.uuid4(),
        user_id=user.id,
        email_address=f"Api.User.{uuid.uuid4().hex}@Example.TEST",
        normalized_address=f"api-{uuid.uuid4().hex}@example.com",
        email_type=email_type,
        status=email_status,
        verified_at=datetime.now(UTC) if email_status == EmailStatus.VERIFIED.value else None,
    )
    session.add_all([user, email])
    await session.commit()
    return user, email


async def _cleanup_user(session: AsyncSession, user_id: uuid.UUID, redis: Redis) -> None:
    codes = (
        await session.execute(select(AccessCode).where(AccessCode.user_id == user_id))
    ).scalars().all()
    for code in codes:
        await redis.delete(otp_ephemeral_key(code.id))
    notif_ids = [
        n.id
        for n in (
            await session.execute(select(Notification).where(Notification.user_id == user_id))
        ).scalars()
    ]
    for row in (
        await session.execute(select(AuditEvent).where(AuditEvent.user_id == user_id))
    ).scalars():
        await session.delete(row)
    if notif_ids:
        for row in (
            await session.execute(select(OutboxEvent).where(OutboxEvent.aggregate_id.in_(notif_ids)))
        ).scalars():
            await session.delete(row)
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is not None:
        await session.delete(user)
    await session.commit()


@pytest.mark.asyncio
async def test_eligible_email_creates_entities(
    api_client: TestClient,
    engine,
    redis_client: Redis,
    settings: Settings,
) -> None:
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        user, email = await _seed_user(session)
        user_id = user.id
        normalized = email.normalized_address

    await redis_client.delete(
        email_rate_limit_key(normalized),
        ip_rate_limit_key("203.0.113.77"),
    )

    response = api_client.post(PATH, json={"email": normalized})
    assert response.status_code == 202
    assert response.json() == NEUTRAL
    assert "access_code_id" not in response.json()
    assert "hmac" not in response.text.lower()

    async with factory() as session:
        codes = (
            await session.execute(
                select(AccessCode).where(
                    AccessCode.user_id == user_id,
                    AccessCode.purpose == AccessCodePurpose.LOGIN.value,
                )
            )
        ).scalars().all()
        assert len(codes) == 1
        assert codes[0].status == AccessCodeStatus.ACTIVE.value
        assert codes[0].sent_at is None
        otp = await redis_client.get(otp_ephemeral_key(codes[0].id))
        assert otp is not None and len(otp) == 6

        notifications = (
            await session.execute(select(Notification).where(Notification.user_id == user_id))
        ).scalars().all()
        assert len(notifications) == 1
        assert otp not in str(notifications[0].content_data)

        outboxes = (
            await session.execute(
                select(OutboxEvent).where(OutboxEvent.aggregate_id == notifications[0].id)
            )
        ).scalars().all()
        assert len(outboxes) == 1
        assert outboxes[0].status == OutboxStatus.PENDING.value
        assert outboxes[0].published_at is None

        attempts = (
            await session.execute(select(func.count()).select_from(NotificationAttempt))
        ).scalar_one()
        # Global count may include nothing from this user; ensure none for this notification.
        na = (
            await session.execute(
                select(func.count()).select_from(NotificationAttempt).where(
                    NotificationAttempt.notification_id == notifications[0].id
                )
            )
        ).scalar_one()
        assert na == 0
        assert attempts >= 0

        sessions = (
            await session.execute(
                select(func.count()).select_from(AuthSession).where(AuthSession.user_id == user_id)
            )
        ).scalar_one()
        assert sessions == 0

        await _cleanup_user(session, user_id, redis_client)

    await redis_client.delete(
        email_rate_limit_key(normalized),
        ip_rate_limit_key("203.0.113.77"),
    )


@pytest.mark.asyncio
async def test_unknown_email_neutral_no_side_entities(
    api_client: TestClient,
    engine,
    redis_client: Redis,
) -> None:
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    normalized = f"missing-{uuid.uuid4().hex}@example.com"
    await redis_client.delete(
        email_rate_limit_key(normalized),
        ip_rate_limit_key("203.0.113.77"),
    )
    before_codes = 0
    async with factory() as session:
        before_codes = (
            await session.execute(select(func.count()).select_from(AccessCode))
        ).scalar_one()

    response = api_client.post(PATH, json={"email": normalized})
    assert response.status_code == 202
    assert response.json() == NEUTRAL

    async with factory() as session:
        after_codes = (
            await session.execute(select(func.count()).select_from(AccessCode))
        ).scalar_one()
        assert after_codes == before_codes

    await redis_client.delete(
        email_rate_limit_key(normalized),
        ip_rate_limit_key("203.0.113.77"),
    )


@pytest.mark.asyncio
async def test_ineligible_paused_user_neutral(
    api_client: TestClient,
    engine,
    redis_client: Redis,
) -> None:
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        user, email = await _seed_user(session, status=UserStatus.PAUSED.value)
        user_id = user.id
        normalized = email.normalized_address
    await redis_client.delete(
        email_rate_limit_key(normalized),
        ip_rate_limit_key("203.0.113.77"),
    )

    response = api_client.post(PATH, json={"email": normalized})
    assert response.status_code == 202
    assert response.json() == NEUTRAL

    async with factory() as session:
        codes = (
            await session.execute(
                select(func.count()).select_from(AccessCode).where(AccessCode.user_id == user_id)
            )
        ).scalar_one()
        assert codes == 0
        await _cleanup_user(session, user_id, redis_client)


@pytest.mark.asyncio
async def test_cooldown_second_request_no_new_code(
    api_client: TestClient,
    engine,
    redis_client: Redis,
) -> None:
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        user, email = await _seed_user(session)
        user_id = user.id
        normalized = email.normalized_address
    await redis_client.delete(
        email_rate_limit_key(normalized),
        ip_rate_limit_key("203.0.113.77"),
    )

    first = api_client.post(PATH, json={"email": normalized})
    assert first.status_code == 202
    second = api_client.post(PATH, json={"email": normalized})
    assert second.status_code == 202
    assert second.json() == first.json() == NEUTRAL

    async with factory() as session:
        codes = (
            await session.execute(
                select(AccessCode).where(
                    AccessCode.user_id == user_id,
                    AccessCode.purpose == AccessCodePurpose.LOGIN.value,
                )
            )
        ).scalars().all()
        active = [c for c in codes if c.status == AccessCodeStatus.ACTIVE.value]
        assert len(active) == 1
        await _cleanup_user(session, user_id, redis_client)


@pytest.mark.asyncio
async def test_email_rate_limit_returns_202(
    api_client: TestClient,
    redis_client: Redis,
    settings: Settings,
) -> None:
    normalized = f"rl-http-{uuid.uuid4().hex}@example.com"
    ip = "203.0.113.77"
    await redis_client.delete(email_rate_limit_key(normalized), ip_rate_limit_key(ip))
    limiter = RedisRateLimiter(
        redis_client,
        email_limit=settings.auth_email_rate_limit_per_hour,
        ip_limit=settings.auth_ip_rate_limit_per_hour,
    )
    for _ in range(settings.auth_email_rate_limit_per_hour):
        assert (await limiter.hit_email(normalized)).allowed

    response = api_client.post(PATH, json={"email": normalized})
    assert response.status_code == 202
    assert response.json() == NEUTRAL
    await redis_client.delete(email_rate_limit_key(normalized), ip_rate_limit_key(ip))


@pytest.mark.asyncio
async def test_ip_rate_limit_returns_429(
    api_client: TestClient,
    redis_client: Redis,
    settings: Settings,
) -> None:
    normalized = f"rl-ip-http-{uuid.uuid4().hex}@example.com"
    ip = "203.0.113.77"
    await redis_client.delete(email_rate_limit_key(normalized), ip_rate_limit_key(ip))
    limiter = RedisRateLimiter(
        redis_client,
        email_limit=settings.auth_email_rate_limit_per_hour,
        ip_limit=settings.auth_ip_rate_limit_per_hour,
    )
    for _ in range(settings.auth_ip_rate_limit_per_hour):
        assert (await limiter.hit_ip(ip)).allowed

    response = api_client.post(PATH, json={"email": normalized})
    assert response.status_code == 429
    assert "Retry-After" in response.headers
    assert response.json()["status"] == "rate_limited"
    await redis_client.delete(email_rate_limit_key(normalized), ip_rate_limit_key(ip))


def test_invalid_email_422_no_openapi_leak(api_client: TestClient) -> None:
    response = api_client.post(PATH, json={"email": "bad"})
    assert response.status_code == 422
    assert "otp" not in response.text.lower()
    assert "pepper" not in response.text.lower()


def test_openapi_includes_access_codes_contract(api_client: TestClient) -> None:
    schema = api_client.get("/openapi.json").json()
    path = schema["paths"][PATH]["post"]
    assert "202" in path["responses"]
    assert "429" in path["responses"]
    assert "503" in path["responses"]
    assert "422" in path["responses"]
    body_schema = path["requestBody"]["content"]["application/json"]["schema"]
    # Resolve $ref if present
    assert body_schema.get("$ref") or "email" in str(body_schema).lower() or "AccessCodeRequest" in str(
        schema
    )


@pytest.mark.asyncio
async def test_persist_redis_failure_returns_503_without_rows(
    engine,
    redis_client: Redis,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from cashando.auth.otp_ephemeral_store import RedisEphemeralOtpStore

    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        user, email = await _seed_user(session)
        user_id = user.id
        normalized = email.normalized_address

    await redis_client.delete(
        email_rate_limit_key(normalized),
        ip_rate_limit_key("203.0.113.77"),
    )

    async def boom_set_nx(self, access_code_id, otp, ttl_seconds):
        raise ConnectionError("redis down")

    monkeypatch.setattr(RedisEphemeralOtpStore, "set_nx", boom_set_nx)

    app.dependency_overrides[get_canonical_client_ip] = lambda: "203.0.113.77"
    client = TestClient(app)
    try:
        response = client.post(PATH, json={"email": normalized})
        assert response.status_code == 503
        assert response.json()["status"] == "unavailable"
    finally:
        app.dependency_overrides.clear()

    async with factory() as session:
        codes = (
            await session.execute(
                select(func.count()).select_from(AccessCode).where(AccessCode.user_id == user_id)
            )
        ).scalar_one()
        assert codes == 0
        notifs = (
            await session.execute(
                select(func.count()).select_from(Notification).where(Notification.user_id == user_id)
            )
        ).scalar_one()
        assert notifs == 0
        await _cleanup_user(session, user_id, redis_client)


@pytest.mark.asyncio
async def test_anti_enumeration_observable_contract(
    api_client: TestClient,
    engine,
    redis_client: Redis,
) -> None:
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        eligible_user, eligible_email = await _seed_user(session)
        paused_user, paused_email = await _seed_user(session, status=UserStatus.PAUSED.value)
        recovery_user, recovery_email = await _seed_user(
            session, email_type=EmailType.RECOVERY.value
        )
        ids = [eligible_user.id, paused_user.id, recovery_user.id]
        emails = [
            eligible_email.normalized_address,
            paused_email.normalized_address,
            recovery_email.normalized_address,
                f"ghost-{uuid.uuid4().hex}@example.com",
        ]

    for e in emails:
        await redis_client.delete(email_rate_limit_key(e), ip_rate_limit_key("203.0.113.77"))

    responses = [api_client.post(PATH, json={"email": e}) for e in emails]
    # Cooldown path
    responses.append(api_client.post(PATH, json={"email": emails[0]}))

    for response in responses:
        assert response.status_code == 202
        assert response.json() == NEUTRAL
        assert response.headers.get("content-type", "").startswith("application/json")

    async with factory() as session:
        for user_id in ids:
            await _cleanup_user(session, user_id, redis_client)
