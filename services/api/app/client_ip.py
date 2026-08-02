"""Client IP resolution for HTTP requests (Historia 1.1D).

Uses ``request.client.host`` only. Does **not** trust ``X-Forwarded-For`` or
``Forwarded`` until trusted-proxy configuration exists for production.
"""

from __future__ import annotations

from fastapi import Request

from cashando.infrastructure.ip import canonicalize_ip


class MissingClientIpError(ValueError):
    """Raised when the ASGI scope has no peer address."""


def resolve_request_client_ip(request: Request) -> str:
    """Return a canonical IPv4/IPv6 string from the direct peer address.

    Raises:
        MissingClientIpError: no ``request.client`` / empty host.
        InvalidClientIpError: host is not a valid IP (e.g. literal hostname).
    """
    if request.client is None or not request.client.host:
        raise MissingClientIpError("client address is required")
    return canonicalize_ip(request.client.host)
