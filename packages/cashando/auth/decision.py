"""Internal decision types for LOGIN access-code requests (Historia 1.1B)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum


class AccessCodeRequestDecisionCode(StrEnum):
    ALLOWED = "ALLOWED"
    UNKNOWN_EMAIL = "UNKNOWN_EMAIL"
    INELIGIBLE_ACCOUNT = "INELIGIBLE_ACCOUNT"
    COOLDOWN_ACTIVE = "COOLDOWN_ACTIVE"
    EMAIL_RATE_LIMITED = "EMAIL_RATE_LIMITED"
    IP_RATE_LIMITED = "IP_RATE_LIMITED"
    INFRASTRUCTURE_ERROR = "INFRASTRUCTURE_ERROR"


@dataclass(frozen=True, slots=True)
class AccessCodeRequestDecision:
    """Internal analysis result — never expose raw codes to HTTP clients."""

    code: AccessCodeRequestDecisionCode
    user_id: uuid.UUID | None = None
    user_email_id: uuid.UUID | None = None
    cooldown_remaining_seconds: int | None = None
    retry_after_seconds: int | None = None
    used_postgres_rate_limit_fallback: bool = False
    ineligibility_reason: str | None = None

    def __repr__(self) -> str:
        return (
            f"AccessCodeRequestDecision(code={self.code!r}, "
            f"user_id={self.user_id!r}, user_email_id={self.user_email_id!r}, "
            f"cooldown_remaining_seconds={self.cooldown_remaining_seconds!r}, "
            f"retry_after_seconds={self.retry_after_seconds!r}, "
            f"used_postgres_rate_limit_fallback={self.used_postgres_rate_limit_fallback!r}, "
            f"ineligibility_reason={self.ineligibility_reason!r})"
        )
