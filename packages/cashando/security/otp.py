"""OTP generation, HMAC-SHA256 hashing, and verification primitives.

Historia 1.1A — no HTTP, Redis, ni persistencia de AccessCode aquí.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from collections.abc import Mapping

_HASH_PREFIX = "hmac-sha256"
_CONTEXT_PREFIX = "cashando-otp"


def generate_access_code() -> str:
    """Return a cryptographically secure six-digit code, preserving leading zeros."""
    return f"{secrets.randbelow(1_000_000):06d}"


def build_otp_mac_context(*, access_code_id: uuid.UUID, purpose: str, code: str) -> str:
    """Canonical MAC context. Keep construction in one place for future fields."""
    return f"{_CONTEXT_PREFIX}|{access_code_id}|{purpose}|{code}"


def hash_access_code(
    *,
    code: str,
    access_code_id: uuid.UUID,
    purpose: str,
    pepper: str,
    pepper_version: str,
) -> str:
    """Return stored hash form: hmac-sha256$<pepper_version>$<hex_digest>."""
    if not pepper:
        raise ValueError("pepper must not be empty")
    if not pepper_version:
        raise ValueError("pepper_version must not be empty")
    if len(code) != 6 or not code.isdigit():
        raise ValueError("code must be exactly six digits")

    context = build_otp_mac_context(
        access_code_id=access_code_id, purpose=purpose, code=code
    )
    digest = hmac.new(
        pepper.encode("utf-8"),
        context.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{_HASH_PREFIX}${pepper_version}${digest}"


def verify_access_code(
    *,
    code: str,
    access_code_id: uuid.UUID,
    purpose: str,
    stored_hash: str,
    peppers_by_version: Mapping[str, str],
) -> bool:
    """Constant-time verification. Invalid format/version/code → False (no raise)."""
    try:
        prefix, version, digest = stored_hash.split("$", 2)
    except ValueError:
        return False
    if prefix != _HASH_PREFIX or not version or not digest:
        return False
    pepper = peppers_by_version.get(version)
    if pepper is None or pepper == "":
        return False
    try:
        expected = hash_access_code(
            code=code,
            access_code_id=access_code_id,
            purpose=purpose,
            pepper=pepper,
            pepper_version=version,
        )
    except ValueError:
        return False
    return hmac.compare_digest(expected, stored_hash)
