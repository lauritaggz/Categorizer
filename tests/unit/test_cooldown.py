"""Unit tests for access-code cooldown based on created_at."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from cashando.auth.cooldown import evaluate_cooldown


def _t(base: datetime, seconds: int) -> datetime:
    return base + timedelta(seconds=seconds)


def test_no_prior_request() -> None:
    now = datetime(2026, 8, 2, 12, 0, tzinfo=UTC)
    status = evaluate_cooldown(now=now, last_created_at=None, cooldown_seconds=60)
    assert status.active is False
    assert status.remaining_seconds == 0


def test_cooldown_active_at_59_seconds() -> None:
    now = datetime(2026, 8, 2, 12, 0, tzinfo=UTC)
    created = _t(now, -59)
    status = evaluate_cooldown(now=now, last_created_at=created, cooldown_seconds=60)
    assert status.active is True
    assert status.remaining_seconds == 1


def test_cooldown_inactive_at_exactly_60_seconds() -> None:
    now = datetime(2026, 8, 2, 12, 0, tzinfo=UTC)
    created = _t(now, -60)
    status = evaluate_cooldown(now=now, last_created_at=created, cooldown_seconds=60)
    assert status.active is False
    assert status.remaining_seconds == 0


def test_cooldown_inactive_after_more_than_60_seconds() -> None:
    now = datetime(2026, 8, 2, 12, 0, tzinfo=UTC)
    created = _t(now, -90)
    status = evaluate_cooldown(now=now, last_created_at=created, cooldown_seconds=60)
    assert status.active is False


def test_invalidated_or_expired_still_count_as_recent_request() -> None:
    # Cooldown does not filter by AccessCode.status — any prior created_at counts.
    now = datetime(2026, 8, 2, 12, 0, tzinfo=UTC)
    created = _t(now, -10)
    status = evaluate_cooldown(now=now, last_created_at=created, cooldown_seconds=60)
    assert status.active is True
    assert status.remaining_seconds == 50
