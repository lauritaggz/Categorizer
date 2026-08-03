from __future__ import annotations

import logging
from uuid import UUID

from redis.asyncio import Redis

from cashando.config import get_settings
from cashando.infrastructure.async_bridge import run_async, with_async_session
from cashando.notifications.process_access_code import ProcessOutboxNotificationService
from cashando.outbox.celery_publisher import CelerySendNotificationPublisher
from cashando.outbox.dispatcher import DispatchOutboxService
from services.worker.app.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="health.ping")
def health_ping() -> dict[str, str]:
    """Tarea técnica de infraestructura (Sprint 0). No modifica datos."""
    return {"status": "pong"}


@celery_app.task(name="cashando.process_statement")
def process_statement(statement_id: str) -> dict[str, str]:
    UUID(statement_id)
    return {"statement_id": statement_id, "status": "stub"}


@celery_app.task(name="cashando.consolidate_period")
def consolidate_period(period_id: str) -> dict[str, str]:
    UUID(period_id)
    return {"period_id": period_id, "status": "stub"}


@celery_app.task(
    name="cashando.send_notification",
    bind=True,
    acks_late=True,
    reject_on_worker_lost=True,
)
def send_notification(self, outbox_event_id: str) -> dict[str, object]:
    """Process a notification.send outbox event. Argument is outbox_event_id only."""
    event_id = UUID(outbox_event_id)
    settings = get_settings()

    async def _run():
        redis = Redis.from_url(settings.redis_url, decode_responses=True)
        try:

            async def _inner(session):
                service = ProcessOutboxNotificationService(
                    session=session,
                    redis=redis,
                    settings=settings,
                )
                return await service.execute(event_id)

            return await with_async_session(_inner, settings=settings)
        finally:
            await redis.aclose()

    result = run_async(_run())
    if result.should_retry:
        raise self.retry(
            countdown=max(1, result.retry_countdown_seconds),
            max_retries=settings.notification_max_attempts,
        )
    return result.as_dict()


@celery_app.task(name="cashando.process_charge")
def process_charge(period_charge_id: str) -> dict[str, str]:
    UUID(period_charge_id)
    return {"period_charge_id": period_charge_id, "status": "stub"}


@celery_app.task(name="cashando.process_retention")
def process_retention(job_id: str) -> dict[str, str]:
    UUID(job_id)
    return {"job_id": job_id, "status": "stub"}


@celery_app.task(
    name="cashando.dispatch_outbox",
    acks_late=True,
    reject_on_worker_lost=True,
)
def dispatch_outbox() -> dict[str, int]:
    settings = get_settings()

    async def _run():
        async def _inner(session):
            service = DispatchOutboxService(
                session=session,
                settings=settings,
                publisher=CelerySendNotificationPublisher(send_notification),
            )
            return await service.execute()

        return await with_async_session(_inner, settings=settings)

    return run_async(_run())


@celery_app.task(name="cashando.detect_stuck_tasks")
def detect_stuck_tasks() -> dict[str, int]:
    return {"detected": 0}
