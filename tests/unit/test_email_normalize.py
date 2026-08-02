"""Unit tests for email normalization (Historia 1.1A)."""

from __future__ import annotations

from cashando.auth.email_normalize import normalize_email_address


def test_strips_outer_whitespace() -> None:
    assert normalize_email_address("  user@example.com  ") == "user@example.com"


def test_lowercases() -> None:
    assert normalize_email_address("User@Example.COM") == "user@example.com"


def test_preserves_plus_alias() -> None:
    assert normalize_email_address("User+Tag@Example.com") == "user+tag@example.com"


def test_preserves_dots_in_local_part() -> None:
    assert normalize_email_address("first.last@Example.com") == "first.last@example.com"


def test_preserves_domain() -> None:
    assert normalize_email_address("a@mail.Example.cl") == "a@mail.example.cl"


def test_already_normalized_is_stable() -> None:
    value = "stable@example.com"
    assert normalize_email_address(value) == value
    assert normalize_email_address(normalize_email_address(value)) == value
