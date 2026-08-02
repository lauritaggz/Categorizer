"""Unit tests for OTP primitives (Historia 1.1A)."""

from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest

from cashando.security.otp import (
    generate_access_code,
    hash_access_code,
    verify_access_code,
)


def test_generate_access_code_returns_six_digit_str() -> None:
    code = generate_access_code()
    assert isinstance(code, str)
    assert len(code) == 6
    assert code.isdigit()


def test_generate_access_code_preserves_leading_zeros() -> None:
    with patch("cashando.security.otp.secrets.randbelow", return_value=42):
        assert generate_access_code() == "000042"


def test_generate_uses_secrets_randbelow() -> None:
    with patch("cashando.security.otp.secrets.randbelow", return_value=7) as mock_rb:
        assert generate_access_code() == "000007"
        mock_rb.assert_called_once_with(1_000_000)


def test_hash_stable_for_same_inputs() -> None:
    code_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    a = hash_access_code(
        code="123456",
        access_code_id=code_id,
        purpose="LOGIN",
        pepper="pepper-a",
        pepper_version="1",
    )
    b = hash_access_code(
        code="123456",
        access_code_id=code_id,
        purpose="LOGIN",
        pepper="pepper-a",
        pepper_version="1",
    )
    assert a == b
    assert a.startswith("hmac-sha256$1$")


def test_hash_changes_when_code_changes() -> None:
    code_id = uuid.uuid4()
    a = hash_access_code(
        code="123456", access_code_id=code_id, purpose="LOGIN", pepper="p", pepper_version="1"
    )
    b = hash_access_code(
        code="123457", access_code_id=code_id, purpose="LOGIN", pepper="p", pepper_version="1"
    )
    assert a != b


def test_hash_changes_when_id_changes() -> None:
    a = hash_access_code(
        code="123456",
        access_code_id=uuid.UUID("11111111-1111-1111-1111-111111111111"),
        purpose="LOGIN",
        pepper="p",
        pepper_version="1",
    )
    b = hash_access_code(
        code="123456",
        access_code_id=uuid.UUID("22222222-2222-2222-2222-222222222222"),
        purpose="LOGIN",
        pepper="p",
        pepper_version="1",
    )
    assert a != b


def test_hash_changes_when_purpose_changes() -> None:
    code_id = uuid.uuid4()
    a = hash_access_code(
        code="123456", access_code_id=code_id, purpose="LOGIN", pepper="p", pepper_version="1"
    )
    b = hash_access_code(
        code="123456",
        access_code_id=code_id,
        purpose="VERIFY_PRIMARY_EMAIL",
        pepper="p",
        pepper_version="1",
    )
    assert a != b


def test_hash_changes_when_pepper_changes() -> None:
    code_id = uuid.uuid4()
    a = hash_access_code(
        code="123456", access_code_id=code_id, purpose="LOGIN", pepper="p1", pepper_version="1"
    )
    b = hash_access_code(
        code="123456", access_code_id=code_id, purpose="LOGIN", pepper="p2", pepper_version="1"
    )
    assert a != b


def test_hash_version_appears_in_stored_format() -> None:
    stored = hash_access_code(
        code="123456",
        access_code_id=uuid.uuid4(),
        purpose="LOGIN",
        pepper="p",
        pepper_version="7",
    )
    assert stored.startswith("hmac-sha256$7$")
    assert "123456" not in stored
    assert "p" not in stored.split("$")[2]


def test_verify_correct_code() -> None:
    code_id = uuid.uuid4()
    stored = hash_access_code(
        code="654321",
        access_code_id=code_id,
        purpose="LOGIN",
        pepper="pepper-ok",
        pepper_version="1",
    )
    assert verify_access_code(
        code="654321",
        access_code_id=code_id,
        purpose="LOGIN",
        stored_hash=stored,
        peppers_by_version={"1": "pepper-ok"},
    )


def test_verify_wrong_code() -> None:
    code_id = uuid.uuid4()
    stored = hash_access_code(
        code="654321",
        access_code_id=code_id,
        purpose="LOGIN",
        pepper="pepper-ok",
        pepper_version="1",
    )
    assert not verify_access_code(
        code="000000",
        access_code_id=code_id,
        purpose="LOGIN",
        stored_hash=stored,
        peppers_by_version={"1": "pepper-ok"},
    )


def test_verify_unknown_version() -> None:
    code_id = uuid.uuid4()
    stored = hash_access_code(
        code="654321",
        access_code_id=code_id,
        purpose="LOGIN",
        pepper="pepper-ok",
        pepper_version="1",
    )
    assert not verify_access_code(
        code="654321",
        access_code_id=code_id,
        purpose="LOGIN",
        stored_hash=stored,
        peppers_by_version={"2": "pepper-ok"},
    )


@pytest.mark.parametrize(
    "stored",
    [
        "",
        "not-a-hash",
        "hmac-sha256$1",
        "sha256$1$deadbeef",
        "hmac-sha256$$abcd",
    ],
)
def test_verify_malformed_format(stored: str) -> None:
    assert not verify_access_code(
        code="123456",
        access_code_id=uuid.uuid4(),
        purpose="LOGIN",
        stored_hash=stored,
        peppers_by_version={"1": "pepper"},
    )
