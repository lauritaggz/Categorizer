"""Ephemeral OTP storage in Redis and PostgreSQL–Redis compensation (Historia 1.1C)."""

from __future__ import annotations

import logging
import uuid
from typing import Protocol

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from cashando.infrastructure.redis_keys import otp_ephemeral_key

logger = logging.getLogger(__name__)


class EphemeralOtpStore(Protocol):
    async def set_nx(self, access_code_id: uuid.UUID, otp: str, ttl_seconds: int) -> bool:
        """Store OTP if absent. Return True on success, False if key already exists."""

    async def get(self, access_code_id: uuid.UUID) -> str | None:
        """Return OTP plaintext if present; never log the value."""
        ...

    async def delete(self, access_code_id: uuid.UUID) -> None:
        """Best-effort delete. Must not raise for ordinary Redis failures."""


class RedisEphemeralOtpStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def set_nx(self, access_code_id: uuid.UUID, otp: str, ttl_seconds: int) -> bool:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        key = otp_ephemeral_key(access_code_id)
        # SET NX EX — atomic; never log otp or key value.
        result = await self._redis.set(key, otp, nx=True, ex=ttl_seconds)
        return bool(result)

    async def get(self, access_code_id: uuid.UUID) -> str | None:
        key = otp_ephemeral_key(access_code_id)
        value = await self._redis.get(key)
        if value is None:
            return None
        return str(value)

    async def delete(self, access_code_id: uuid.UUID) -> None:
        key = otp_ephemeral_key(access_code_id)
        try:
            await self._redis.delete(key)
        except RedisError:
            logger.warning(
                "auth_otp_redis_delete_failed",
                extra={"access_code_id": str(access_code_id)},
            )


class OtpCoordinationError(Exception):
    """Redis coordination failed before or during PostgreSQL commit."""


class OtpRedisUnavailableError(OtpCoordinationError):
    pass


class OtpRedisKeyExistsError(OtpCoordinationError):
    pass


class OtpPostgresCommitError(OtpCoordinationError):
    pass


async def commit_after_otp_set_nx(
    *,
    session: AsyncSession,
    otp_store: EphemeralOtpStore,
    access_code_id: uuid.UUID,
    otp: str,
    ttl_seconds: int,
) -> None:
    """SET NX ephemeral OTP, then COMMIT. Compensate on failure.

    Preconditions: PostgreSQL changes are flushed but not committed.

    1. Redis SET NX + TTL
    2. On Redis failure / NX miss → rollback PostgreSQL (no orphan OTP written by us)
    3. On commit failure → best-effort DEL Redis, then rollback
    """
    try:
        stored = await otp_store.set_nx(access_code_id, otp, ttl_seconds)
    except RedisError as exc:
        await session.rollback()
        raise OtpRedisUnavailableError("redis_set_nx_failed") from exc
    except (OSError, TimeoutError, ConnectionError) as exc:
        await session.rollback()
        raise OtpRedisUnavailableError("redis_set_nx_failed") from exc

    if not stored:
        await session.rollback()
        raise OtpRedisKeyExistsError("redis_otp_key_exists")

    try:
        await session.commit()
    except Exception as exc:
        await otp_store.delete(access_code_id)
        try:
            await session.rollback()
        except Exception:
            logger.exception("auth_otp_postgres_rollback_after_commit_failure")
        raise OtpPostgresCommitError("postgres_commit_failed") from exc
