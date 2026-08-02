"""Unit tests for LoginAttempt result mapping."""

from __future__ import annotations

from cashando.auth.decision import AccessCodeRequestDecision, AccessCodeRequestDecisionCode
from cashando.auth.login_attempts import map_decision_to_login_attempt_result
from cashando.models.enums import LoginAttemptResult


def test_allowed_maps_to_code_requested() -> None:
    result, reason = map_decision_to_login_attempt_result(
        AccessCodeRequestDecision(code=AccessCodeRequestDecisionCode.ALLOWED)
    )
    assert result == LoginAttemptResult.CODE_REQUESTED.value
    assert reason is None


def test_ip_and_email_rate_limited() -> None:
    ip_r, ip_f = map_decision_to_login_attempt_result(
        AccessCodeRequestDecision(code=AccessCodeRequestDecisionCode.IP_RATE_LIMITED)
    )
    email_r, email_f = map_decision_to_login_attempt_result(
        AccessCodeRequestDecision(code=AccessCodeRequestDecisionCode.EMAIL_RATE_LIMITED)
    )
    assert ip_r == LoginAttemptResult.RATE_LIMITED.value
    assert email_r == LoginAttemptResult.RATE_LIMITED.value
    assert ip_f == "ip_rate_limited"
    assert email_f == "email_rate_limited"


def test_unknown_email_uses_controlled_failure_reason() -> None:
    result, reason = map_decision_to_login_attempt_result(
        AccessCodeRequestDecision(code=AccessCodeRequestDecisionCode.UNKNOWN_EMAIL)
    )
    assert result == LoginAttemptResult.CODE_REQUESTED.value
    assert reason == "unknown_email"


def test_paused_user_maps_to_account_paused() -> None:
    result, reason = map_decision_to_login_attempt_result(
        AccessCodeRequestDecision(
            code=AccessCodeRequestDecisionCode.INELIGIBLE_ACCOUNT,
            ineligibility_reason="user_paused",
        )
    )
    assert result == LoginAttemptResult.ACCOUNT_PAUSED.value
    assert reason == "user_paused"
