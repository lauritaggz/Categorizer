"""Redis key builders for auth rate limiting (no raw PII in keys)."""

from __future__ import annotations

import hashlib


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def email_rate_limit_key(normalized_email: str) -> str:
    return f"auth:rl:email:{_sha256_hex(normalized_email)}"


def ip_rate_limit_key(canonical_ip: str) -> str:
    return f"auth:rl:ip:{_sha256_hex(canonical_ip)}"
