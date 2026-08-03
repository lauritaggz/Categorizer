"""In-memory notification sender for unit tests."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

from cashando.notifications.sender import (
    PreparedMessage,
    SendOutcomeCode,
    SendResult,
)


@dataclass
class InMemoryNotificationSender:
    provider_name: str = "memory"
    messages: list[PreparedMessage] = field(default_factory=list)
    next_result: SendResult | None = None

    async def send(self, message: PreparedMessage) -> SendResult:
        if self.next_result is not None:
            result = self.next_result
            if result.code is SendOutcomeCode.ACCEPTED:
                self.messages.append(message)
            return result
        self.messages.append(message)
        return SendResult(
            code=SendOutcomeCode.ACCEPTED,
            provider_message_id=f"mem-{uuid4().hex[:12]}",
            occurred_at=datetime.now(UTC),
            retryable=False,
        )
