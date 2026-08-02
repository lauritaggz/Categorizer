"""API exception types mapped to safe HTTP responses (Historia 1.1D)."""

from __future__ import annotations


class SafeServiceUnavailableError(Exception):
    """Maps to HTTP 503 with a generic body — no internal details."""
