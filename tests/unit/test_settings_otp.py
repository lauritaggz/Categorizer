"""Unit tests for OTP-related Settings (Historia 1.1A)."""

from __future__ import annotations

import pytest
from pydantic import SecretStr, ValidationError

from cashando.config import Settings


def _base(**overrides: object) -> Settings:
    data: dict[str, object] = {
        "otp_pepper": SecretStr("dev-test-otp-pepper-distinct"),
        "otp_pepper_version": "1",
        "secret_key": "dev-test-secret-key",
    }
    data.update(overrides)
    return Settings(**data)  # type: ignore[arg-type]


def test_defaults_match_approved_auth_limits() -> None:
    settings = _base()
    assert settings.auth_otp_ttl_seconds == 600
    assert settings.auth_code_resend_seconds == 60
    assert settings.auth_email_rate_limit_per_hour == 10
    assert settings.auth_ip_rate_limit_per_hour == 30
    assert settings.otp_pepper_version == "1"


def test_empty_pepper_rejected() -> None:
    with pytest.raises(ValidationError):
        _base(otp_pepper=SecretStr(""))
    with pytest.raises(ValidationError):
        _base(otp_pepper=SecretStr("   "))


def test_invalid_numeric_limits_rejected() -> None:
    with pytest.raises(ValidationError):
        _base(auth_otp_ttl_seconds=0)
    with pytest.raises(ValidationError):
        _base(auth_code_resend_seconds=-1)
    with pytest.raises(ValidationError):
        _base(auth_email_rate_limit_per_hour=0)
    with pytest.raises(ValidationError):
        _base(auth_ip_rate_limit_per_hour=-5)


def test_repr_and_dump_hide_pepper() -> None:
    settings = _base(otp_pepper=SecretStr("super-secret-pepper-value"))
    rendered = repr(settings)
    dumped = settings.model_dump()
    assert "super-secret-pepper-value" not in rendered
    assert "**********" in rendered
    assert dumped["otp_pepper"] == "**********"
    assert "super-secret-pepper-value" not in str(dumped)


def test_pepper_must_differ_from_secret_key() -> None:
    with pytest.raises(ValidationError):
        _base(otp_pepper=SecretStr("same"), secret_key="same")
