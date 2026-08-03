"""Celery publisher adapter for outbox dispatch."""

from __future__ import annotations

import uuid
from typing import Any


class CelerySendNotificationPublisher:
    def __init__(self, send_task: Any) -> None:
        self._send_task = send_task

    def publish_send_notification(self, outbox_event_id: uuid.UUID) -> None:
        # Argument is solely the outbox event id — never OTP or PII.
        self._send_task.delay(str(outbox_event_id))
