"""Safe LoginAttempt recording for access-code request analysis (1.1B)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from cashando.auth.decision import AccessCodeRequestDecision, AccessCodeRequestDecisionCode
from cashando.infrastructure.clock import Clock
from cashando.models.entities import LoginAttempt
from cashando.models.enums import LoginAttemptResult, UserStatus

# Mapping internal decisions → existing LoginAttemptResult enum values.
# Documented in DECISION_LOG (DEC-AUTH-004). No enum changes in 1.1B.
_FAILURE_REASONS = {
    AccessCodeRequestDecisionCode.UNKNOWN_EMAIL: "unknown_email",
    AccessCodeRequestDecisionCode.INELIGIBLE_ACCOUNT: "ineligible_account",
    AccessCodeRequestDecisionCode.COOLDOWN_ACTIVE: "cooldown_active",
    AccessCodeRequestDecisionCode.EMAIL_RATE_LIMITED: "email_rate_limited",
    AccessCodeRequestDecisionCode.IP_RATE_LIMITED: "ip_rate_limited",
    AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR: "infrastructure_error",
}


@dataclass(frozen=True, slots=True)
class LoginAttemptRecordInput:
    normalized_email: str
    canonical_ip: str
    decision: AccessCodeRequestDecision


def map_decision_to_login_attempt_result(
    decision: AccessCodeRequestDecision,
) -> tuple[str, str | None]:
    """Return (LoginAttemptResult value, failure_reason)."""
    code = decision.code
    if code is AccessCodeRequestDecisionCode.ALLOWED:
        return LoginAttemptResult.CODE_REQUESTED.value, None
    if code is AccessCodeRequestDecisionCode.IP_RATE_LIMITED:
        return LoginAttemptResult.RATE_LIMITED.value, _FAILURE_REASONS[code]
    if code is AccessCodeRequestDecisionCode.EMAIL_RATE_LIMITED:
        return LoginAttemptResult.RATE_LIMITED.value, _FAILURE_REASONS[code]
    if code is AccessCodeRequestDecisionCode.INELIGIBLE_ACCOUNT:
        reason = decision.ineligibility_reason or _FAILURE_REASONS[code]
        if reason == f"user_{UserStatus.PAUSED.value.lower()}":
            return LoginAttemptResult.ACCOUNT_PAUSED.value, reason
        if reason == f"user_{UserStatus.DELETED.value.lower()}":
            return LoginAttemptResult.ACCOUNT_DELETED.value, reason
        if reason == f"user_{UserStatus.DELETION_PENDING.value.lower()}":
            return LoginAttemptResult.ACCOUNT_DELETED.value, reason
        # Closest compatible for other ineligible cases (pending, recovery, email status).
        return LoginAttemptResult.CODE_REQUESTED.value, reason
    if code is AccessCodeRequestDecisionCode.UNKNOWN_EMAIL:
        # No dedicated enum; store CODE_REQUESTED + controlled failure_reason.
        return LoginAttemptResult.CODE_REQUESTED.value, _FAILURE_REASONS[code]
    if code is AccessCodeRequestDecisionCode.COOLDOWN_ACTIVE:
        return LoginAttemptResult.CODE_REQUESTED.value, _FAILURE_REASONS[code]
    if code is AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR:
        return LoginAttemptResult.CODE_REQUESTED.value, _FAILURE_REASONS[code]
    return LoginAttemptResult.CODE_REQUESTED.value, "unmapped_decision"


class LoginAttemptRecorder:
    def __init__(self, session: AsyncSession, clock: Clock) -> None:
        self._session = session
        self._clock = clock

    async def record(self, payload: LoginAttemptRecordInput) -> LoginAttempt:
        result, failure_reason = map_decision_to_login_attempt_result(payload.decision)
        attempt = LoginAttempt(
            id=uuid.uuid4(),
            email_address_normalized=payload.normalized_email,
            user_id=payload.decision.user_id,
            ip_address=payload.canonical_ip,
            result=result,
            failure_reason=failure_reason,
            attempted_at=self._clock.now(),
        )
        self._session.add(attempt)
        await self._session.flush()
        return attempt
