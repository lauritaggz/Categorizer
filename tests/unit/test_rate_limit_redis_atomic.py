"""Unit tests for Redis Lua rate-limit script behavior via doubles."""

from __future__ import annotations

import pytest

from cashando.infrastructure.rate_limit import RedisRateLimiter


class _ScriptProbe:
    def __init__(self) -> None:
        self.calls: list[tuple[list[str], list[object]]] = []
        self._count = 0

    async def __call__(self, keys: list[str], args: list[object]):
        self.calls.append((keys, args))
        self._count += 1
        # Mimic Lua: first hit TTL=3600
        return [self._count, 3600]


class _RedisProbe:
    def __init__(self) -> None:
        self.script = _ScriptProbe()
        self.expire_calls: list[tuple[str, int]] = []

    def register_script(self, script: str):
        assert "INCR" in script and "EXPIRE" in script
        return self.script

    async def expire(self, key: str, seconds: int) -> None:
        self.expire_calls.append((key, seconds))


@pytest.mark.asyncio
async def test_redis_hit_uses_single_atomic_script() -> None:
    redis = _RedisProbe()
    limiter = RedisRateLimiter(redis, email_limit=10, ip_limit=30)  # type: ignore[arg-type]
    first = await limiter.hit_email("user@example.com")
    second = await limiter.hit_email("user@example.com")
    assert first.allowed and first.count == 1
    assert second.allowed and second.count == 2
    assert len(redis.script.calls) == 2
    # EXPIRE only inside Lua on first incr — Python expire not used on happy path
    assert redis.expire_calls == []
    key = redis.script.calls[0][0][0]
    assert key.startswith("auth:rl:email:")
    assert "user@example.com" not in key
