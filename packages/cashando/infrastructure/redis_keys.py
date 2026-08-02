"""Redis key builders for auth (no raw PII in rate-limit keys)."""

from __future__ import annotations

import hashlib
import uuid


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def email_rate_limit_key(normalized_email: str) -> str:
    return f"auth:rl:email:{_sha256_hex(normalized_email)}"


def ip_rate_limit_key(canonical_ip: str) -> str:
    return f"auth:rl:ip:{_sha256_hex(canonical_ip)}"


def otp_ephemeral_key(access_code_id: uuid.UUID) -> str:
    """Opaque ephemeral OTP key — access_code_id only, never email."""
    return f"auth:otp:{access_code_id}"
