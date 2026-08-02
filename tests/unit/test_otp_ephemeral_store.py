"""Unit tests for ephemeral OTP Redis coordination (Historia 1.1C)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

import pytest
from redis.exceptions import RedisError

from cashando.auth.otp_ephemeral_store import (
    OtpPostgresCommitError,
    OtpRedisKeyExistsError,
    OtpRedisUnavailableError,
    commit_after_otp_set_nx,
)
from cashando.infrastructure.redis_keys import otp_ephemeral_key


@dataclass
class FakeOtpStore:
    set_result: bool = True
    set_error: Exception | None = None
    deleted: list[uuid.UUID] = field(default_factory=list)
    set_calls: list[tuple[uuid.UUID, str, int]] = field(default_factory=list)

    async def set_nx(self, access_code_id: uuid.UUID, otp: str, ttl_seconds: int) -> bool:
        self.set_calls.append((access_code_id, otp, ttl_seconds))
        if self.set_error is not None:
            raise self.set_error
        return self.set_result

    async def delete(self, access_code_id: uuid.UUID) -> None:
        self.deleted.append(access_code_id)


@dataclass
class FakeSession:
    committed: bool = False
    rolled_back: bool = False
    commit_error: Exception | None = None

    async def commit(self) -> None:
        if self.commit_error is not None:
            raise self.commit_error
        self.committed = True

    async def rollback(self) -> None:
        self.rolled_back = True


def test_otp_ephemeral_key_uses_access_code_id_only() -> None:
    access_code_id = uuid.uuid4()
    key = otp_ephemeral_key(access_code_id)
    assert key == f"auth:otp:{access_code_id}"
    assert "@" not in key
    assert "example" not in key


@pytest.mark.asyncio
async def test_commit_after_otp_set_nx_success() -> None:
    session = FakeSession()
    store = FakeOtpStore(set_result=True)
    access_code_id = uuid.uuid4()
    await commit_after_otp_set_nx(
        session=session,  # type: ignore[arg-type]
        otp_store=store,
        access_code_id=access_code_id,
        otp="123456",
        ttl_seconds=600,
    )
    assert session.committed is True
    assert session.rolled_back is False
    assert store.deleted == []
    assert store.set_calls[0][0] == access_code_id
    assert store.set_calls[0][2] == 600


@pytest.mark.asyncio
async def test_redis_failure_rolls_back_postgres() -> None:
    session = FakeSession()
    store = FakeOtpStore(set_error=RedisError("down"))
    with pytest.raises(OtpRedisUnavailableError):
        await commit_after_otp_set_nx(
            session=session,  # type: ignore[arg-type]
            otp_store=store,
            access_code_id=uuid.uuid4(),
            otp="123456",
            ttl_seconds=600,
        )
    assert session.rolled_back is True
    assert session.committed is False
    assert store.deleted == []


@pytest.mark.asyncio
async def test_set_nx_false_rolls_back_postgres() -> None:
    session = FakeSession()
    store = FakeOtpStore(set_result=False)
    with pytest.raises(OtpRedisKeyExistsError):
        await commit_after_otp_set_nx(
            session=session,  # type: ignore[arg-type]
            otp_store=store,
            access_code_id=uuid.uuid4(),
            otp="123456",
            ttl_seconds=600,
        )
    assert session.rolled_back is True
    assert session.committed is False


@pytest.mark.asyncio
async def test_commit_failure_deletes_redis_best_effort() -> None:
    access_code_id = uuid.uuid4()
    session = FakeSession(commit_error=RuntimeError("commit boom"))
    store = FakeOtpStore(set_result=True)
    with pytest.raises(OtpPostgresCommitError):
        await commit_after_otp_set_nx(
            session=session,  # type: ignore[arg-type]
            otp_store=store,
            access_code_id=access_code_id,
            otp="123456",
            ttl_seconds=600,
        )
    assert store.deleted == [access_code_id]
    assert session.rolled_back is True
    assert session.committed is False
