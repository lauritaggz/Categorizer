"""Outbox claim + Celery publish for notification.send (Historia 1.1E)."""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta
from typing import Protocol

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from cashando.auth.persist_access_code_request import OUTBOX_EVENT_TYPE
from cashando.config import Settings
from cashando.infrastructure.clock import Clock, SystemClock
from cashando.models.entities import OutboxEvent
from cashando.models.enums import OutboxStatus

logger = logging.getLogger(__name__)


class CeleryPublisher(Protocol):
    def publish_send_notification(self, outbox_event_id: uuid.UUID) -> None:
        """Enqueue Celery task with outbox_event_id only."""


class DispatchOutboxService:
    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        publisher: CeleryPublisher,
        clock: Clock | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._publisher = publisher
        self._clock = clock or SystemClock()

    async def execute(self) -> dict[str, int]:
        now = self._clock.now()
        batch_size = self._settings.outbox_batch_size

        claimed = (
            await self._session.execute(
                select(OutboxEvent)
                .where(
                    OutboxEvent.event_type == OUTBOX_EVENT_TYPE,
                    OutboxEvent.available_at <= now,
                    or_(
                        OutboxEvent.status == OutboxStatus.PENDING.value,
                        OutboxEvent.status == OutboxStatus.FAILED_RETRYABLE.value,
                    ),
                )
                .order_by(OutboxEvent.available_at.asc())
                .limit(batch_size)
                .with_for_update(skip_locked=True)
            )
        ).scalars().all()

        if not claimed:
            await self._session.commit()
            return {"claimed": 0, "published": 0, "failed": 0, "skipped": 0}

        for event in claimed:
            event.status = OutboxStatus.PUBLISHING.value
        await self._session.commit()

        published = 0
        failed = 0
        for event in claimed:
            try:
                self._publisher.publish_send_notification(event.id)
            except Exception:
                logger.exception(
                    "outbox_celery_publish_failed",
                    extra={"outbox_event_id": str(event.id)},
                )
                await self._mark_publish_failure(event.id)
                failed += 1
                continue

            await self._mark_published(event.id)
            published += 1
            logger.info(
                "outbox_published",
                extra={"outbox_event_id": str(event.id)},
            )

        return {
            "claimed": len(claimed),
            "published": published,
            "failed": failed,
            "skipped": 0,
        }

    async def _mark_published(self, outbox_event_id: uuid.UUID) -> None:
        now = self._clock.now()
        await self._session.execute(
            update(OutboxEvent)
            .where(OutboxEvent.id == outbox_event_id)
            .values(
                status=OutboxStatus.PUBLISHED.value,
                published_at=now,
            )
        )
        await self._session.commit()

    async def _mark_publish_failure(self, outbox_event_id: uuid.UUID) -> None:
        now = self._clock.now()
        event = (
            await self._session.execute(
                select(OutboxEvent).where(OutboxEvent.id == outbox_event_id)
            )
        ).scalar_one()
        event.status = OutboxStatus.FAILED_RETRYABLE.value
        event.attempt_count = int(event.attempt_count or 0) + 1
        event.last_error_code = "celery_publish_failed"
        event.available_at = now + timedelta(
            seconds=self._settings.notification_retry_base_seconds
            * max(1, event.attempt_count)
        )
        event.published_at = None
        await self._session.commit()
