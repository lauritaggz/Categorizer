"""Cooldown checks for LOGIN access-code requests based on AccessCode.created_at."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cashando.infrastructure.clock import Clock
from cashando.models.entities import AccessCode
from cashando.models.enums import AccessCodePurpose


@dataclass(frozen=True, slots=True)
class CooldownStatus:
    active: bool
    remaining_seconds: int = 0
    last_created_at: datetime | None = None


class AccessCodeCooldownRepository:
    def __init__(self, session: AsyncSession, clock: Clock, cooldown_seconds: int) -> None:
        self._session = session
        self._clock = clock
        self._cooldown_seconds = cooldown_seconds

    async def check_login_cooldown(self, user_email_id: uuid.UUID) -> CooldownStatus:
        stmt = (
            select(AccessCode.created_at)
            .where(
                AccessCode.user_email_id == user_email_id,
                AccessCode.purpose == AccessCodePurpose.LOGIN.value,
            )
            .order_by(AccessCode.created_at.desc())
            .limit(1)
        )
        last_created_at = (await self._session.execute(stmt)).scalar_one_or_none()
        return evaluate_cooldown(
            now=self._clock.now(),
            last_created_at=last_created_at,
            cooldown_seconds=self._cooldown_seconds,
        )


def evaluate_cooldown(
    *,
    now: datetime,
    last_created_at: datetime | None,
    cooldown_seconds: int,
) -> CooldownStatus:
    """Pure cooldown evaluation — any status of prior code counts as a request."""
    if last_created_at is None:
        return CooldownStatus(active=False, remaining_seconds=0, last_created_at=None)

    created = last_created_at
    if created.tzinfo is None:
        # Defensive: treat naive timestamps as UTC-equivalent for comparison math.
        from datetime import UTC

        created = created.replace(tzinfo=UTC)

    elapsed = now - created
    window = timedelta(seconds=cooldown_seconds)
    if elapsed < window:
        remaining = int((window - elapsed).total_seconds())
        # Clamp: if somehow negative due to clock skew, treat as inactive.
        if remaining <= 0:
            return CooldownStatus(active=False, remaining_seconds=0, last_created_at=created)
        return CooldownStatus(
            active=True,
            remaining_seconds=remaining,
            last_created_at=created,
        )
    return CooldownStatus(active=False, remaining_seconds=0, last_created_at=created)
