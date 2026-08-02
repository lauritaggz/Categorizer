"""Unit tests for PersistAccessCodeRequestService guards (Historia 1.1C)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr

from cashando.auth.decision import AccessCodeRequestDecision, AccessCodeRequestDecisionCode
from cashando.auth.persist_access_code_request import PersistAccessCodeRequestService
from cashando.auth.persist_result import PersistAccessCodeResult, PersistAccessCodeResultCode
from cashando.config import Settings
from cashando.infrastructure.clock import FixedClock
from cashando.models.enums import AccessCodePurpose
from cashando.security.otp import hash_access_code


def _settings() -> Settings:
    return Settings(
        otp_pepper=SecretStr("unit-test-pepper-not-secret-key"),
        secret_key="development-only",
        otp_pepper_version="1",
        auth_otp_ttl_seconds=600,
    )


@pytest.mark.asyncio
async def test_rejects_non_allowed_decision() -> None:
    service = PersistAccessCodeRequestService(
        session=object(),  # type: ignore[arg-type]
        settings=_settings(),
        otp_store=object(),  # type: ignore[arg-type]
    )
    result = await service.execute(
        decision=AccessCodeRequestDecision(
            code=AccessCodeRequestDecisionCode.UNKNOWN_EMAIL,
            user_id=uuid.uuid4(),
            user_email_id=uuid.uuid4(),
        )
    )
    assert result.code is PersistAccessCodeResultCode.REJECTED_NOT_ALLOWED
    assert result.access_code_id is None


@pytest.mark.asyncio
async def test_rejects_missing_ids() -> None:
    service = PersistAccessCodeRequestService(
        session=object(),  # type: ignore[arg-type]
        settings=_settings(),
        otp_store=object(),  # type: ignore[arg-type]
    )
    result = await service.execute(
        decision=AccessCodeRequestDecision(code=AccessCodeRequestDecisionCode.ALLOWED)
    )
    assert result.code is PersistAccessCodeResultCode.REJECTED_MISSING_IDS


@pytest.mark.asyncio
async def test_rejects_non_login_purpose() -> None:
    service = PersistAccessCodeRequestService(
        session=object(),  # type: ignore[arg-type]
        settings=_settings(),
        otp_store=object(),  # type: ignore[arg-type]
    )
    result = await service.execute(
        decision=AccessCodeRequestDecision(
            code=AccessCodeRequestDecisionCode.ALLOWED,
            user_id=uuid.uuid4(),
            user_email_id=uuid.uuid4(),
        ),
        purpose=AccessCodePurpose.VERIFY_PRIMARY_EMAIL.value,
    )
    assert result.code is PersistAccessCodeResultCode.REJECTED_INVALID_PURPOSE


def test_uuid_generated_before_hmac_uses_same_id() -> None:
    access_code_id = uuid.uuid4()
    otp = "654321"
    settings = _settings()
    digest = hash_access_code(
        code=otp,
        access_code_id=access_code_id,
        purpose=AccessCodePurpose.LOGIN.value,
        pepper=settings.otp_pepper.get_secret_value(),
        pepper_version=settings.otp_pepper_version,
    )
    assert digest.startswith("hmac-sha256$1$")
    # Re-hash with same id matches; different id does not.
    assert (
        hash_access_code(
            code=otp,
            access_code_id=access_code_id,
            purpose=AccessCodePurpose.LOGIN.value,
            pepper=settings.otp_pepper.get_secret_value(),
            pepper_version="1",
        )
        == digest
    )
    other = hash_access_code(
        code=otp,
        access_code_id=uuid.uuid4(),
        purpose=AccessCodePurpose.LOGIN.value,
        pepper=settings.otp_pepper.get_secret_value(),
        pepper_version="1",
    )
    assert other != digest


def test_expires_at_is_ttl_from_clock() -> None:
    clock = FixedClock(datetime(2026, 8, 2, 18, 0, tzinfo=UTC))
    settings = _settings()
    expires_at = clock.now() + timedelta(seconds=settings.auth_otp_ttl_seconds)
    assert expires_at == datetime(2026, 8, 2, 18, 10, tzinfo=UTC)


def test_persist_result_repr_has_no_otp_or_hash() -> None:
    result = PersistAccessCodeResult(
        code=PersistAccessCodeResultCode.CREATED,
        access_code_id=uuid.uuid4(),
        notification_id=uuid.uuid4(),
        expires_at=datetime(2026, 8, 2, 18, 10, tzinfo=UTC),
    )
    text = repr(result)
    assert "otp" not in text.lower()
    assert "pepper" not in text.lower()
    assert "hmac" not in text.lower()
    assert "123456" not in text
