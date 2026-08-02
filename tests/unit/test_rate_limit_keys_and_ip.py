"""Unit tests for IP canonicalization and Redis rate-limit key digests."""

from __future__ import annotations

import pytest

from cashando.infrastructure.ip import InvalidClientIpError, canonicalize_ip
from cashando.infrastructure.redis_keys import email_rate_limit_key, ip_rate_limit_key


def test_canonicalize_ipv4() -> None:
    assert canonicalize_ip("127.0.0.1") == "127.0.0.1"
    assert canonicalize_ip(" 8.8.8.8 ") == "8.8.8.8"


def test_canonicalize_ipv6() -> None:
    assert canonicalize_ip("::1") == "::1"
    # Compressed canonical form
    assert canonicalize_ip("2001:0db8:0000:0000:0000:0000:0000:0001") == "2001:db8::1"


@pytest.mark.parametrize("raw", ["", "  ", "not-an-ip", "999.1.1.1", None])
def test_invalid_ip_raises(raw: str | None) -> None:
    with pytest.raises(InvalidClientIpError):
        canonicalize_ip(raw)  # type: ignore[arg-type]


def test_rate_limit_keys_hide_pii() -> None:
    email = "user+tag@example.com"
    ip = "203.0.113.10"
    ek = email_rate_limit_key(email)
    ik = ip_rate_limit_key(ip)
    assert ek.startswith("auth:rl:email:")
    assert ik.startswith("auth:rl:ip:")
    assert email not in ek
    assert "example.com" not in ek
    assert ip not in ik
    assert email_rate_limit_key(email) == ek
    assert ip_rate_limit_key(canonicalize_ip(ip)) == ik
