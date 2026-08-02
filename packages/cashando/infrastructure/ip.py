"""IP canonicalization for rate limiting (no X-Forwarded-For parsing here)."""

from __future__ import annotations

import ipaddress


class InvalidClientIpError(ValueError):
    """Raised when a client IP string cannot be parsed."""


def canonicalize_ip(raw_ip: str) -> str:
    """Validate and return a canonical IPv4/IPv6 textual form.

    Raises InvalidClientIpError for empty or invalid input.
    """
    if raw_ip is None or not str(raw_ip).strip():
        raise InvalidClientIpError("client IP is required")
    try:
        return str(ipaddress.ip_address(raw_ip.strip()))
    except ValueError as exc:
        raise InvalidClientIpError("client IP is invalid") from exc
