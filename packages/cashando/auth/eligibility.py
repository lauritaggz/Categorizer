"""Eligibility lookup for LOGIN access-code requests."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cashando.models.entities import User, UserEmail
from cashando.models.enums import EmailStatus, EmailType, UserStatus

_ELIGIBLE_EMAIL_STATUSES = frozenset(
    {
        EmailStatus.VERIFIED.value,
        EmailStatus.DELIVERY_WARNING.value,
    }
)


class EligibilityKind(StrEnum):
    UNKNOWN = "UNKNOWN"
    INELIGIBLE = "INELIGIBLE"
    ELIGIBLE = "ELIGIBLE"


@dataclass(frozen=True, slots=True)
class EligibilityResult:
    kind: EligibilityKind
    user_id: uuid.UUID | None = None
    user_email_id: uuid.UUID | None = None
    reason: str | None = None


def evaluate_eligibility(*, user_status: str, email_type: str, email_status: str) -> EligibilityResult:
    """Pure eligibility rules (also used by unit tests without DB)."""
    if email_type != EmailType.PRIMARY.value:
        return EligibilityResult(kind=EligibilityKind.INELIGIBLE, reason="email_not_primary")
    if email_status in {
        EmailStatus.PENDING_VERIFICATION.value,
        EmailStatus.UNAVAILABLE.value,
        EmailStatus.REPLACED.value,
        EmailStatus.DELETED.value,
    }:
        return EligibilityResult(kind=EligibilityKind.INELIGIBLE, reason=f"email_{email_status.lower()}")
    if user_status != UserStatus.ACTIVE.value:
        return EligibilityResult(kind=EligibilityKind.INELIGIBLE, reason=f"user_{user_status.lower()}")
    if email_status not in _ELIGIBLE_EMAIL_STATUSES:
        return EligibilityResult(kind=EligibilityKind.INELIGIBLE, reason=f"email_{email_status.lower()}")
    return EligibilityResult(kind=EligibilityKind.ELIGIBLE)


class EligibilityRepository:
    """Load PRIMARY UserEmail + User in one join (no N+1)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def resolve_primary_login_email(self, normalized_email: str) -> EligibilityResult:
        stmt = (
            select(UserEmail, User)
            .join(User, User.id == UserEmail.user_id)
            .where(
                UserEmail.normalized_address == normalized_email,
                UserEmail.email_type == EmailType.PRIMARY.value,
            )
            .limit(1)
        )
        row = (await self._session.execute(stmt)).first()
        if row is None:
            return EligibilityResult(kind=EligibilityKind.UNKNOWN)

        user_email, user = row
        result = evaluate_eligibility(
            user_status=user.status,
            email_type=user_email.email_type,
            email_status=user_email.status,
        )
        if result.kind == EligibilityKind.ELIGIBLE:
            return EligibilityResult(
                kind=EligibilityKind.ELIGIBLE,
                user_id=user.id,
                user_email_id=user_email.id,
            )
        return EligibilityResult(
            kind=EligibilityKind.INELIGIBLE,
            user_id=user.id,
            user_email_id=user_email.id,
            reason=result.reason,
        )
