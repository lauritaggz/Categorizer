"""Unit tests for AccessCodeRequestDecisionService orchestration."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from pydantic import SecretStr

from cashando.auth.cooldown import CooldownStatus
from cashando.auth.decision import AccessCodeRequestDecisionCode
from cashando.auth.eligibility import EligibilityKind, EligibilityResult
from cashando.auth.request_decision_service import AccessCodeRequestDecisionService
from cashando.config import Settings
from cashando.infrastructure.clock import FixedClock
from cashando.infrastructure.rate_limit import RateLimitOutcome


def _settings() -> Settings:
    return Settings(
        otp_pepper=SecretStr("unit-test-otp-pepper"),
        secret_key="unit-test-secret-key",
        auth_code_resend_seconds=60,
        auth_email_rate_limit_per_hour=10,
        auth_ip_rate_limit_per_hour=30,
    )


@dataclass
class FakeRateLimiter:
    ip_outcome: RateLimitOutcome
    email_outcome: RateLimitOutcome
    ip_calls: int = 0
    email_calls: int = 0

    async def hit_ip(self, canonical_ip: str) -> RateLimitOutcome:
        self.ip_calls += 1
        return self.ip_outcome

    async def hit_email(self, normalized_email: str) -> RateLimitOutcome:
        self.email_calls += 1
        return self.email_outcome


@dataclass
class FakeEligibility:
    result: EligibilityResult
    calls: int = 0

    async def resolve_primary_login_email(self, normalized_email: str) -> EligibilityResult:
        self.calls += 1
        return self.result


@dataclass
class FakeCooldown:
    status: CooldownStatus
    calls: int = 0

    async def check_login_cooldown(self, user_email_id: uuid.UUID) -> CooldownStatus:
        self.calls += 1
        return self.status


@dataclass
class FakeLoginAttempts:
    records: list = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        self.records = []

    async def record(self, payload) -> object:
        self.records.append(payload)
        return object()


def _allowed_rl() -> RateLimitOutcome:
    return RateLimitOutcome(allowed=True, count=1, limit=10, retry_after_seconds=0)


def _blocked_rl(*, retry: int = 100) -> RateLimitOutcome:
    return RateLimitOutcome(allowed=False, count=99, limit=10, retry_after_seconds=retry)


@pytest.mark.asyncio
async def test_ip_limit_stops_before_lookup() -> None:
    eligibility = FakeEligibility(
        EligibilityResult(kind=EligibilityKind.ELIGIBLE, user_id=uuid.uuid4(), user_email_id=uuid.uuid4())
    )
    cooldown = FakeCooldown(CooldownStatus(active=False))
    limiter = FakeRateLimiter(ip_outcome=_blocked_rl(retry=42), email_outcome=_allowed_rl())
    attempts = FakeLoginAttempts()
    service = AccessCodeRequestDecisionService(
        settings=_settings(),
        eligibility=eligibility,  # type: ignore[arg-type]
        cooldown=cooldown,  # type: ignore[arg-type]
        rate_limiter=limiter,  # type: ignore[arg-type]
        login_attempts=attempts,  # type: ignore[arg-type]
        clock=FixedClock(datetime(2026, 8, 2, tzinfo=UTC)),
    )
    decision = await service.analyze(normalized_email="a@example.com", client_ip="203.0.113.1")
    assert decision.code is AccessCodeRequestDecisionCode.IP_RATE_LIMITED
    assert decision.retry_after_seconds == 42
    assert limiter.ip_calls == 1
    assert limiter.email_calls == 0
    assert eligibility.calls == 0
    assert cooldown.calls == 0
    assert len(attempts.records) == 1


@pytest.mark.asyncio
async def test_email_limit_is_silent_decision() -> None:
    eligibility = FakeEligibility(EligibilityResult(kind=EligibilityKind.UNKNOWN))
    service = AccessCodeRequestDecisionService(
        settings=_settings(),
        eligibility=eligibility,  # type: ignore[arg-type]
        cooldown=FakeCooldown(CooldownStatus(active=False)),  # type: ignore[arg-type]
        rate_limiter=FakeRateLimiter(_allowed_rl(), _blocked_rl()),  # type: ignore[arg-type]
        login_attempts=FakeLoginAttempts(),  # type: ignore[arg-type]
    )
    decision = await service.analyze(normalized_email="a@example.com", client_ip="203.0.113.1")
    assert decision.code is AccessCodeRequestDecisionCode.EMAIL_RATE_LIMITED
    assert eligibility.calls == 0


@pytest.mark.asyncio
async def test_unknown_email_skips_cooldown() -> None:
    cooldown = FakeCooldown(CooldownStatus(active=True, remaining_seconds=30))
    service = AccessCodeRequestDecisionService(
        settings=_settings(),
        eligibility=FakeEligibility(EligibilityResult(kind=EligibilityKind.UNKNOWN)),  # type: ignore[arg-type]
        cooldown=cooldown,  # type: ignore[arg-type]
        rate_limiter=FakeRateLimiter(_allowed_rl(), _allowed_rl()),  # type: ignore[arg-type]
        login_attempts=FakeLoginAttempts(),  # type: ignore[arg-type]
    )
    decision = await service.analyze(normalized_email="missing@example.com", client_ip="203.0.113.1")
    assert decision.code is AccessCodeRequestDecisionCode.UNKNOWN_EMAIL
    assert cooldown.calls == 0


@pytest.mark.asyncio
async def test_ineligible_skips_cooldown() -> None:
    cooldown = FakeCooldown(CooldownStatus(active=True, remaining_seconds=30))
    service = AccessCodeRequestDecisionService(
        settings=_settings(),
        eligibility=FakeEligibility(  # type: ignore[arg-type]
            EligibilityResult(
                kind=EligibilityKind.INELIGIBLE,
                user_id=uuid.uuid4(),
                user_email_id=uuid.uuid4(),
                reason="user_paused",
            )
        ),
        cooldown=cooldown,  # type: ignore[arg-type]
        rate_limiter=FakeRateLimiter(_allowed_rl(), _allowed_rl()),  # type: ignore[arg-type]
        login_attempts=FakeLoginAttempts(),  # type: ignore[arg-type]
    )
    decision = await service.analyze(normalized_email="paused@example.com", client_ip="203.0.113.1")
    assert decision.code is AccessCodeRequestDecisionCode.INELIGIBLE_ACCOUNT
    assert cooldown.calls == 0


@pytest.mark.asyncio
async def test_eligible_without_cooldown_allowed() -> None:
    user_id = uuid.uuid4()
    email_id = uuid.uuid4()
    service = AccessCodeRequestDecisionService(
        settings=_settings(),
        eligibility=FakeEligibility(  # type: ignore[arg-type]
            EligibilityResult(kind=EligibilityKind.ELIGIBLE, user_id=user_id, user_email_id=email_id)
        ),
        cooldown=FakeCooldown(CooldownStatus(active=False)),  # type: ignore[arg-type]
        rate_limiter=FakeRateLimiter(_allowed_rl(), _allowed_rl()),  # type: ignore[arg-type]
        login_attempts=FakeLoginAttempts(),  # type: ignore[arg-type]
    )
    decision = await service.analyze(normalized_email="ok@example.com", client_ip="203.0.113.1")
    assert decision.code is AccessCodeRequestDecisionCode.ALLOWED
    assert decision.user_id == user_id
    assert decision.user_email_id == email_id


@pytest.mark.asyncio
async def test_eligible_with_cooldown() -> None:
    email_id = uuid.uuid4()
    service = AccessCodeRequestDecisionService(
        settings=_settings(),
        eligibility=FakeEligibility(  # type: ignore[arg-type]
            EligibilityResult(kind=EligibilityKind.ELIGIBLE, user_id=uuid.uuid4(), user_email_id=email_id)
        ),
        cooldown=FakeCooldown(CooldownStatus(active=True, remaining_seconds=12)),  # type: ignore[arg-type]
        rate_limiter=FakeRateLimiter(_allowed_rl(), _allowed_rl()),  # type: ignore[arg-type]
        login_attempts=FakeLoginAttempts(),  # type: ignore[arg-type]
    )
    decision = await service.analyze(normalized_email="ok@example.com", client_ip="203.0.113.1")
    assert decision.code is AccessCodeRequestDecisionCode.COOLDOWN_ACTIVE
    assert decision.cooldown_remaining_seconds == 12


@pytest.mark.asyncio
async def test_invalid_ip_infrastructure_error() -> None:
    service = AccessCodeRequestDecisionService(
        settings=_settings(),
        eligibility=FakeEligibility(EligibilityResult(kind=EligibilityKind.UNKNOWN)),  # type: ignore[arg-type]
        cooldown=FakeCooldown(CooldownStatus(active=False)),  # type: ignore[arg-type]
        rate_limiter=FakeRateLimiter(_allowed_rl(), _allowed_rl()),  # type: ignore[arg-type]
        login_attempts=FakeLoginAttempts(),  # type: ignore[arg-type]
    )
    decision = await service.analyze(normalized_email="a@example.com", client_ip="not-an-ip")
    assert decision.code is AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR


@dataclass
class BoomRateLimiter:
    async def hit_ip(self, canonical_ip: str) -> RateLimitOutcome:
        raise RuntimeError("redis and pg down")

    async def hit_email(self, normalized_email: str) -> RateLimitOutcome:
        raise RuntimeError("redis and pg down")


@pytest.mark.asyncio
async def test_rate_limiter_total_failure_is_infrastructure_error() -> None:
    service = AccessCodeRequestDecisionService(
        settings=_settings(),
        eligibility=FakeEligibility(EligibilityResult(kind=EligibilityKind.UNKNOWN)),  # type: ignore[arg-type]
        cooldown=FakeCooldown(CooldownStatus(active=False)),  # type: ignore[arg-type]
        rate_limiter=BoomRateLimiter(),  # type: ignore[arg-type]
        login_attempts=FakeLoginAttempts(),  # type: ignore[arg-type]
    )
    decision = await service.analyze(normalized_email="a@example.com", client_ip="203.0.113.1")
    assert decision.code is AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR
