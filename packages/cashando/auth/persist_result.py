"""Internal result types for transactional LOGIN access-code persistence (1.1C)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class PersistAccessCodeResultCode(StrEnum):
    CREATED = "CREATED"
    REJECTED_NOT_ALLOWED = "REJECTED_NOT_ALLOWED"
    REJECTED_MISSING_IDS = "REJECTED_MISSING_IDS"
    REJECTED_INVALID_PURPOSE = "REJECTED_INVALID_PURPOSE"
    CONCURRENCY_CONFLICT = "CONCURRENCY_CONFLICT"
    REDIS_UNAVAILABLE = "REDIS_UNAVAILABLE"
    REDIS_KEY_EXISTS = "REDIS_KEY_EXISTS"
    INFRASTRUCTURE_ERROR = "INFRASTRUCTURE_ERROR"


@dataclass(frozen=True, slots=True)
class PersistAccessCodeResult:
    """Safe internal outcome — never includes OTP, hash, or pepper."""

    code: PersistAccessCodeResultCode
    access_code_id: uuid.UUID | None = None
    notification_id: uuid.UUID | None = None
    outbox_event_id: uuid.UUID | None = None
    expires_at: datetime | None = None

    def __repr__(self) -> str:
        return (
            f"PersistAccessCodeResult(code={self.code!r}, "
            f"access_code_id={self.access_code_id!r}, "
            f"notification_id={self.notification_id!r}, "
            f"outbox_event_id={self.outbox_event_id!r}, "
            f"expires_at={self.expires_at!r})"
        )
