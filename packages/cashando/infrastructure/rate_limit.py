"""Atomic fixed-window rate limiting (Redis) with PostgreSQL LoginAttempt fallback."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cashando.infrastructure.clock import Clock
from cashando.infrastructure.redis_keys import email_rate_limit_key, ip_rate_limit_key
from cashando.models.entities import LoginAttempt

logger = logging.getLogger(__name__)

# Atomic INCR + EXPIRE-only-when-new-key. Returns [count, ttl_seconds].
_RATE_LIMIT_LUA = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
local ttl = redis.call('TTL', KEYS[1])
return {current, ttl}
"""


@dataclass(frozen=True, slots=True)
class RateLimitOutcome:
    allowed: bool
    count: int
    limit: int
    retry_after_seconds: int
    used_postgres_fallback: bool = False


class RateLimiter(Protocol):
    async def hit_email(self, normalized_email: str) -> RateLimitOutcome: ...

    async def hit_ip(self, canonical_ip: str) -> RateLimitOutcome: ...


class RedisRateLimiter:
    """Fixed one-hour window using a Lua script (INCR + EXPIRE atomic)."""

    WINDOW_SECONDS = 3600

    def __init__(
        self,
        redis: Redis,
        *,
        email_limit: int,
        ip_limit: int,
        session: AsyncSession | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._redis = redis
        self._email_limit = email_limit
        self._ip_limit = ip_limit
        self._session = session
        self._clock = clock
        self._script = redis.register_script(_RATE_LIMIT_LUA)

    async def hit_email(self, normalized_email: str) -> RateLimitOutcome:
        key = email_rate_limit_key(normalized_email)
        try:
            return await self._hit_redis(key, self._email_limit)
        except (RedisError, OSError, TimeoutError, ConnectionError):
            logger.warning("auth_rate_limit_redis_fallback", extra={"scope": "email"})
            return await self._hit_postgres_fallback(
                scope="email",
                normalized_email=normalized_email,
                canonical_ip=None,
                limit=self._email_limit,
            )

    async def hit_ip(self, canonical_ip: str) -> RateLimitOutcome:
        key = ip_rate_limit_key(canonical_ip)
        try:
            return await self._hit_redis(key, self._ip_limit)
        except (RedisError, OSError, TimeoutError, ConnectionError):
            logger.warning("auth_rate_limit_redis_fallback", extra={"scope": "ip"})
            return await self._hit_postgres_fallback(
                scope="ip",
                normalized_email=None,
                canonical_ip=canonical_ip,
                limit=self._ip_limit,
            )

    async def _hit_redis(self, key: str, limit: int) -> RateLimitOutcome:
        count, ttl = await self._script(keys=[key], args=[self.WINDOW_SECONDS])
        count_i = int(count)
        ttl_i = int(ttl)
        if ttl_i < 0:
            # Key without TTL should not happen with the Lua script; fail closed via expire.
            await self._redis.expire(key, self.WINDOW_SECONDS)
            ttl_i = self.WINDOW_SECONDS
        allowed = count_i <= limit
        retry_after = ttl_i if not allowed else 0
        return RateLimitOutcome(
            allowed=allowed,
            count=count_i,
            limit=limit,
            retry_after_seconds=retry_after,
            used_postgres_fallback=False,
        )

    async def _hit_postgres_fallback(
        self,
        *,
        scope: str,
        normalized_email: str | None,
        canonical_ip: str | None,
        limit: int,
    ) -> RateLimitOutcome:
        if self._session is None or self._clock is None:
            raise RuntimeError("PostgreSQL rate-limit fallback requires session and clock")

        now = self._clock.now()
        window_start = now - timedelta(seconds=self.WINDOW_SECONDS)
        stmt = select(func.count()).select_from(LoginAttempt).where(
            LoginAttempt.attempted_at >= window_start
        )
        if scope == "email":
            if normalized_email is None:
                raise RuntimeError("normalized_email required for email fallback")
            stmt = stmt.where(LoginAttempt.email_address_normalized == normalized_email)
        else:
            if canonical_ip is None:
                raise RuntimeError("canonical_ip required for ip fallback")
            stmt = stmt.where(LoginAttempt.ip_address == canonical_ip)

        count_i = int((await self._session.execute(stmt)).scalar_one())
        # This hit is not yet persisted; include it in the window count.
        projected = count_i + 1
        allowed = projected <= limit
        retry_after = self.WINDOW_SECONDS if not allowed else 0
        return RateLimitOutcome(
            allowed=allowed,
            count=projected,
            limit=limit,
            retry_after_seconds=retry_after,
            used_postgres_fallback=True,
        )


class AlwaysFailRedisRateLimiter:
    """Test double that forces PostgreSQL fallback."""

    def __init__(self, fallback: RedisRateLimiter) -> None:
        self._fallback = fallback

    async def hit_email(self, normalized_email: str) -> RateLimitOutcome:
        return await self._fallback._hit_postgres_fallback(
            scope="email",
            normalized_email=normalized_email,
            canonical_ip=None,
            limit=self._fallback._email_limit,
        )

    async def hit_ip(self, canonical_ip: str) -> RateLimitOutcome:
        return await self._fallback._hit_postgres_fallback(
            scope="ip",
            normalized_email=None,
            canonical_ip=canonical_ip,
            limit=self._fallback._ip_limit,
        )
