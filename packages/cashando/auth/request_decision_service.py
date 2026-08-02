"""Application service: decide whether a LOGIN access-code request may continue.

Historia 1.1B — no OTP generation, notifications, outbox, or HTTP.
"""

from __future__ import annotations

import logging

from cashando.auth.cooldown import AccessCodeCooldownRepository
from cashando.auth.decision import AccessCodeRequestDecision, AccessCodeRequestDecisionCode
from cashando.auth.eligibility import EligibilityKind, EligibilityRepository
from cashando.auth.login_attempts import LoginAttemptRecordInput, LoginAttemptRecorder
from cashando.config import Settings
from cashando.infrastructure.clock import Clock, SystemClock
from cashando.infrastructure.ip import InvalidClientIpError, canonicalize_ip
from cashando.infrastructure.rate_limit import RateLimiter

logger = logging.getLogger(__name__)


class AccessCodeRequestDecisionService:
    def __init__(
        self,
        *,
        settings: Settings,
        eligibility: EligibilityRepository,
        cooldown: AccessCodeCooldownRepository,
        rate_limiter: RateLimiter,
        login_attempts: LoginAttemptRecorder,
        clock: Clock | None = None,
        record_attempts: bool = True,
    ) -> None:
        self._settings = settings
        self._eligibility = eligibility
        self._cooldown = cooldown
        self._rate_limiter = rate_limiter
        self._login_attempts = login_attempts
        self._clock = clock or SystemClock()
        self._record_attempts = record_attempts

    async def analyze(
        self,
        *,
        normalized_email: str,
        client_ip: str,
    ) -> AccessCodeRequestDecision:
        try:
            canonical_ip = canonicalize_ip(client_ip)
        except InvalidClientIpError:
            decision = AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR,
                ineligibility_reason="invalid_client_ip",
            )
            # Do not persist arbitrary IP keys; still avoid leaking in logs.
            logger.warning("auth_access_code_invalid_client_ip")
            return decision

        try:
            ip_limit = await self._rate_limiter.hit_ip(canonical_ip)
        except (OSError, TimeoutError, ConnectionError, RuntimeError):
            logger.exception("auth_access_code_ip_rate_limit_failed")
            return AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR,
                ineligibility_reason="rate_limit_unavailable",
            )

        if not ip_limit.allowed:
            decision = AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.IP_RATE_LIMITED,
                retry_after_seconds=ip_limit.retry_after_seconds,
                used_postgres_rate_limit_fallback=ip_limit.used_postgres_fallback,
            )
            await self._maybe_record(normalized_email, canonical_ip, decision)
            return decision

        try:
            email_limit = await self._rate_limiter.hit_email(normalized_email)
        except (OSError, TimeoutError, ConnectionError, RuntimeError):
            logger.exception("auth_access_code_email_rate_limit_failed")
            return AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR,
                ineligibility_reason="rate_limit_unavailable",
                used_postgres_rate_limit_fallback=False,
            )

        if not email_limit.allowed:
            decision = AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.EMAIL_RATE_LIMITED,
                used_postgres_rate_limit_fallback=email_limit.used_postgres_fallback,
            )
            await self._maybe_record(normalized_email, canonical_ip, decision)
            return decision

        try:
            eligibility = await self._eligibility.resolve_primary_login_email(normalized_email)
        except (OSError, TimeoutError, ConnectionError, RuntimeError):
            logger.exception("auth_access_code_eligibility_lookup_failed")
            return AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR,
                ineligibility_reason="eligibility_lookup_failed",
            )

        if eligibility.kind is EligibilityKind.UNKNOWN:
            decision = AccessCodeRequestDecision(code=AccessCodeRequestDecisionCode.UNKNOWN_EMAIL)
            await self._maybe_record(normalized_email, canonical_ip, decision)
            return decision

        if eligibility.kind is EligibilityKind.INELIGIBLE:
            decision = AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.INELIGIBLE_ACCOUNT,
                user_id=eligibility.user_id,
                user_email_id=eligibility.user_email_id,
                ineligibility_reason=eligibility.reason,
            )
            await self._maybe_record(normalized_email, canonical_ip, decision)
            return decision

        assert eligibility.user_email_id is not None
        try:
            cooldown = await self._cooldown.check_login_cooldown(eligibility.user_email_id)
        except (OSError, TimeoutError, ConnectionError, RuntimeError):
            logger.exception("auth_access_code_cooldown_failed")
            return AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR,
                user_id=eligibility.user_id,
                user_email_id=eligibility.user_email_id,
                ineligibility_reason="cooldown_lookup_failed",
            )

        if cooldown.active:
            decision = AccessCodeRequestDecision(
                code=AccessCodeRequestDecisionCode.COOLDOWN_ACTIVE,
                user_id=eligibility.user_id,
                user_email_id=eligibility.user_email_id,
                cooldown_remaining_seconds=cooldown.remaining_seconds,
                used_postgres_rate_limit_fallback=(
                    ip_limit.used_postgres_fallback or email_limit.used_postgres_fallback
                ),
            )
            await self._maybe_record(normalized_email, canonical_ip, decision)
            return decision

        decision = AccessCodeRequestDecision(
            code=AccessCodeRequestDecisionCode.ALLOWED,
            user_id=eligibility.user_id,
            user_email_id=eligibility.user_email_id,
            used_postgres_rate_limit_fallback=(
                ip_limit.used_postgres_fallback or email_limit.used_postgres_fallback
            ),
        )
        await self._maybe_record(normalized_email, canonical_ip, decision)
        return decision

    async def _maybe_record(
        self,
        normalized_email: str,
        canonical_ip: str,
        decision: AccessCodeRequestDecision,
    ) -> None:
        if not self._record_attempts:
            return
        try:
            await self._login_attempts.record(
                LoginAttemptRecordInput(
                    normalized_email=normalized_email,
                    canonical_ip=canonical_ip,
                    decision=decision,
                )
            )
        except (OSError, TimeoutError, ConnectionError, RuntimeError):
            logger.exception("auth_access_code_login_attempt_record_failed")
            # Recording failure must not invent ALLOWED; caller already has decision.
