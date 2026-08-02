"""Unit tests for LOGIN eligibility rules."""

from __future__ import annotations

import pytest

from cashando.auth.eligibility import EligibilityKind, evaluate_eligibility
from cashando.models.enums import EmailStatus, EmailType, UserStatus


def test_active_primary_verified_eligible() -> None:
    result = evaluate_eligibility(
        user_status=UserStatus.ACTIVE.value,
        email_type=EmailType.PRIMARY.value,
        email_status=EmailStatus.VERIFIED.value,
    )
    assert result.kind is EligibilityKind.ELIGIBLE


def test_active_primary_delivery_warning_eligible() -> None:
    result = evaluate_eligibility(
        user_status=UserStatus.ACTIVE.value,
        email_type=EmailType.PRIMARY.value,
        email_status=EmailStatus.DELIVERY_WARNING.value,
    )
    assert result.kind is EligibilityKind.ELIGIBLE


@pytest.mark.parametrize(
    ("email_type", "email_status", "user_status"),
    [
        (EmailType.RECOVERY.value, EmailStatus.VERIFIED.value, UserStatus.ACTIVE.value),
        (EmailType.PRIMARY.value, EmailStatus.PENDING_VERIFICATION.value, UserStatus.ACTIVE.value),
        (EmailType.PRIMARY.value, EmailStatus.UNAVAILABLE.value, UserStatus.ACTIVE.value),
        (EmailType.PRIMARY.value, EmailStatus.REPLACED.value, UserStatus.ACTIVE.value),
        (EmailType.PRIMARY.value, EmailStatus.DELETED.value, UserStatus.ACTIVE.value),
        (EmailType.PRIMARY.value, EmailStatus.VERIFIED.value, UserStatus.PAUSED.value),
        (EmailType.PRIMARY.value, EmailStatus.VERIFIED.value, UserStatus.RECOVERY_REQUIRED.value),
        (EmailType.PRIMARY.value, EmailStatus.VERIFIED.value, UserStatus.DELETION_PENDING.value),
        (EmailType.PRIMARY.value, EmailStatus.VERIFIED.value, UserStatus.DELETED.value),
        (EmailType.PRIMARY.value, EmailStatus.VERIFIED.value, UserStatus.PENDING_VERIFICATION.value),
    ],
)
def test_ineligible_combinations(email_type: str, email_status: str, user_status: str) -> None:
    result = evaluate_eligibility(
        user_status=user_status,
        email_type=email_type,
        email_status=email_status,
    )
    assert result.kind is EligibilityKind.INELIGIBLE
