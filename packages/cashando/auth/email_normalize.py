"""Email normalization for already-validated addresses (EmailStr upstream)."""

from __future__ import annotations


def normalize_email_address(email: str) -> str:
    """Normalize a validated email for ``UserEmail.normalized_address``.

    Convention (no prior app writer existed): strip outer whitespace and
    lowercase the full address. Does **not** remove dots, ``+`` tags, or
    apply provider-specific rules (e.g. Gmail).
    """
    return email.strip().lower()
