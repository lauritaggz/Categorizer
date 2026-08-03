"""Notification sender interface and controlled outcomes (Historia 1.1E)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol


class SendOutcomeCode(StrEnum):
    ACCEPTED = "ACCEPTED"
    TEMPORARY_FAILURE = "TEMPORARY_FAILURE"
    PERMANENT_FAILURE = "PERMANENT_FAILURE"


@dataclass(frozen=True, slots=True)
class PreparedMessage:
    """Outbound message. Callers must not log ``body`` (may contain OTP)."""

    to_address: str
    subject: str
    body: str
    notification_id: str
    product_name: str = "CashAndo"

    def __repr__(self) -> str:
        return (
            f"PreparedMessage(notification_id={self.notification_id!r}, "
            f"subject={self.subject!r}, body_len={len(self.body)})"
        )


@dataclass(frozen=True, slots=True)
class SendResult:
    code: SendOutcomeCode
    provider_message_id: str | None = None
    occurred_at: datetime | None = None
    failure_code: str | None = None
    retryable: bool = False

    def __repr__(self) -> str:
        return (
            f"SendResult(code={self.code!r}, "
            f"provider_message_id={self.provider_message_id!r}, "
            f"failure_code={self.failure_code!r}, retryable={self.retryable!r})"
        )


class NotificationSender(Protocol):
    provider_name: str

    async def send(self, message: PreparedMessage) -> SendResult:
        """Deliver a prepared message. Must never log OTP or body."""
