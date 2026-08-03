"""Process ACCESS_CODE notifications from Outbox (Historia 1.1E).

State transitions (existing enums only):

Notification:
  PENDING|TEMPORARY_FAILURE → SENDING → ACCEPTED
  SENDING → TEMPORARY_FAILURE | PERMANENT_FAILURE | EXPIRED | CANCELLED
  ACCEPTED → no-op (idempotent)

NotificationAttempt:
  STARTED → ACCEPTED | TEMPORARY_FAILURE | PERMANENT_FAILURE

AccessCode:
  ACTIVE + accepted → sent_at set (status stays ACTIVE)
  ACTIVE + expired → EXPIRED
  ACTIVE + hmac/otp/permanent → INVALIDATED

Outbox remains PUBLISHED after successful dispatch; worker does not reopen it.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cashando.auth.otp_ephemeral_store import RedisEphemeralOtpStore
from cashando.auth.persist_access_code_request import (
    ENTITY_TYPE_ACCESS_CODE,
    NOTIFICATION_TYPE_ACCESS_CODE,
    OUTBOX_EVENT_TYPE,
)
from cashando.config import Settings
from cashando.infrastructure.clock import Clock, SystemClock
from cashando.models.entities import AccessCode, Notification, NotificationAttempt, OutboxEvent, UserEmail
from cashando.models.enums import (
    AccessCodeStatus,
    NotificationAttemptStatus,
    NotificationStatus,
    OutboxStatus,
)
from cashando.notifications.access_code_template import compose_access_code_message
from cashando.notifications.dev_mailbox import build_notification_sender
from cashando.notifications.sender import NotificationSender, SendOutcomeCode
from cashando.security.otp import verify_access_code

logger = logging.getLogger(__name__)

_SUCCESS_ATTEMPT = frozenset(
    {
        NotificationAttemptStatus.ACCEPTED.value,
        NotificationAttemptStatus.SUCCEEDED.value,
    }
)


@dataclass(frozen=True, slots=True)
class ProcessNotificationResult:
    status: str
    notification_id: str | None = None
    access_code_id: str | None = None
    attempt_number: int | None = None
    should_retry: bool = False
    retry_countdown_seconds: int = 0

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "notification_id": self.notification_id,
            "access_code_id": self.access_code_id,
            "attempt_number": self.attempt_number,
            "should_retry": self.should_retry,
            "retry_countdown_seconds": self.retry_countdown_seconds,
        }


class ProcessOutboxNotificationService:
    def __init__(
        self,
        *,
        session: AsyncSession,
        redis: Redis,
        settings: Settings,
        sender: NotificationSender | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._session = session
        self._redis = redis
        self._otp_store = RedisEphemeralOtpStore(redis)
        self._settings = settings
        self._clock = clock or SystemClock()
        self._sender = sender or build_notification_sender(
            env=settings.env,
            provider=settings.notification_provider,
            mailbox_path=settings.dev_mailbox_path,
        )

    async def execute(self, outbox_event_id: uuid.UUID) -> ProcessNotificationResult:
        now = self._clock.now()
        outbox = (
            await self._session.execute(
                select(OutboxEvent).where(OutboxEvent.id == outbox_event_id)
            )
        ).scalar_one_or_none()
        if outbox is None:
            return ProcessNotificationResult(status="outbox_not_found")
        if outbox.event_type != OUTBOX_EVENT_TYPE:
            return ProcessNotificationResult(status="unsupported_event_type")

        payload = outbox.payload_safe if isinstance(outbox.payload_safe, dict) else {}
        try:
            notification_id = uuid.UUID(str(payload["notification_id"]))
            access_code_id = uuid.UUID(str(payload["access_code_id"]))
        except (KeyError, ValueError, TypeError):
            return ProcessNotificationResult(status="invalid_payload")

        notification = (
            await self._session.execute(
                select(Notification)
                .where(Notification.id == notification_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if notification is None:
            return ProcessNotificationResult(status="notification_not_found")

        if notification.status in {
            NotificationStatus.ACCEPTED.value,
            NotificationStatus.SENT.value,
        }:
            return ProcessNotificationResult(
                status="already_delivered",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
            )

        if await self._has_successful_attempt(notification_id):
            return ProcessNotificationResult(
                status="already_delivered",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
            )

        access_code = (
            await self._session.execute(
                select(AccessCode).where(AccessCode.id == access_code_id).with_for_update()
            )
        ).scalar_one_or_none()
        if access_code is None:
            return ProcessNotificationResult(status="access_code_not_found")

        if (
            notification.related_entity_type != ENTITY_TYPE_ACCESS_CODE
            or notification.related_entity_id != access_code_id
            or notification.notification_type != NOTIFICATION_TYPE_ACCESS_CODE
        ):
            return ProcessNotificationResult(status="relationship_mismatch")

        if notification.recipient_user_email_id != access_code.user_email_id:
            return ProcessNotificationResult(status="recipient_mismatch")

        user_email = (
            await self._session.execute(
                select(UserEmail).where(UserEmail.id == notification.recipient_user_email_id)
            )
        ).scalar_one_or_none()
        if user_email is None:
            return ProcessNotificationResult(status="recipient_missing")

        attempt_number = await self._next_attempt_number(notification_id)
        if attempt_number > self._settings.notification_max_attempts:
            await self._finalize_permanent(
                notification=notification,
                access_code=access_code,
                attempt_number=attempt_number,
                now=now,
                failure_code="max_attempts_exceeded",
                invalidate_code=True,
            )
            await self._session.commit()
            await self._otp_store.delete(access_code_id)
            return ProcessNotificationResult(
                status="max_attempts_exceeded",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
                attempt_number=attempt_number,
            )

        # Preconditions on AccessCode
        if access_code.sent_at is not None:
            return ProcessNotificationResult(
                status="already_sent",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
            )

        if access_code.status != AccessCodeStatus.ACTIVE.value:
            await self._mark_notification_cancelled(notification, now, "access_code_not_active")
            await self._session.commit()
            await self._otp_store.delete(access_code_id)
            return ProcessNotificationResult(
                status="access_code_not_active",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
            )

        if access_code.expires_at <= now:
            access_code.status = AccessCodeStatus.EXPIRED.value
            access_code.invalidated_at = now
            notification.status = NotificationStatus.EXPIRED.value
            notification.completed_at = now
            await self._session.commit()
            await self._otp_store.delete(access_code_id)
            return ProcessNotificationResult(
                status="access_code_expired",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
            )

        otp = await self._otp_store.get(access_code_id)
        if otp is None:
            # OTP cannot be recovered — definitive for this request while code still "active".
            await self._finalize_permanent(
                notification=notification,
                access_code=access_code,
                attempt_number=attempt_number,
                now=now,
                failure_code="otp_missing",
                invalidate_code=True,
            )
            await self._session.commit()
            return ProcessNotificationResult(
                status="otp_missing",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
                attempt_number=attempt_number,
            )

        if len(otp) != 6 or not otp.isdigit():
            await self._finalize_permanent(
                notification=notification,
                access_code=access_code,
                attempt_number=attempt_number,
                now=now,
                failure_code="otp_malformed",
                invalidate_code=True,
            )
            await self._session.commit()
            await self._otp_store.delete(access_code_id)
            return ProcessNotificationResult(
                status="otp_malformed",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
                attempt_number=attempt_number,
            )

        peppers = {
            self._settings.otp_pepper_version: self._settings.otp_pepper.get_secret_value()
        }
        if not verify_access_code(
            code=otp,
            access_code_id=access_code_id,
            purpose=access_code.purpose,
            stored_hash=access_code.code_hash,
            peppers_by_version=peppers,
        ):
            await self._finalize_permanent(
                notification=notification,
                access_code=access_code,
                attempt_number=attempt_number,
                now=now,
                failure_code="otp_hmac_mismatch",
                invalidate_code=True,
            )
            await self._session.commit()
            await self._otp_store.delete(access_code_id)
            return ProcessNotificationResult(
                status="otp_hmac_mismatch",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
                attempt_number=attempt_number,
            )

        expires_in_minutes = max(
            1, int((access_code.expires_at - now).total_seconds() // 60) or 1
        )
        content = notification.content_data if isinstance(notification.content_data, dict) else {}
        if "expires_in_minutes" in content:
            try:
                expires_in_minutes = max(1, int(content["expires_in_minutes"]))
            except (TypeError, ValueError):
                pass

        message = compose_access_code_message(
            to_address=user_email.email_address,
            otp=otp,
            expires_in_minutes=expires_in_minutes,
            notification_id=str(notification_id),
        )
        otp = ""  # drop local binding before send logging paths

        notification.status = NotificationStatus.SENDING.value
        attempt = NotificationAttempt(
            id=uuid.uuid4(),
            notification_id=notification_id,
            attempt_number=attempt_number,
            provider=getattr(self._sender, "provider_name", "unknown"),
            idempotency_key=f"notification:{notification_id}:attempt:{attempt_number}",
            status=NotificationAttemptStatus.STARTED.value,
            started_at=now,
        )
        self._session.add(attempt)
        await self._session.flush()

        send_result = await self._sender.send(message)

        if send_result.code is SendOutcomeCode.ACCEPTED:
            finished = send_result.occurred_at or self._clock.now()
            attempt.status = NotificationAttemptStatus.ACCEPTED.value
            attempt.finished_at = finished
            attempt.provider_message_id = send_result.provider_message_id
            attempt.retryable = False
            notification.status = NotificationStatus.ACCEPTED.value
            notification.sent_at = finished
            notification.completed_at = finished
            access_code.sent_at = finished
            if outbox.status != OutboxStatus.PUBLISHED.value:
                outbox.status = OutboxStatus.PUBLISHED.value
                outbox.published_at = finished
            await self._session.commit()
            try:
                await self._otp_store.delete(access_code_id)
            except (RedisError, OSError, TimeoutError, ConnectionError):
                logger.warning(
                    "otp_delete_after_accept_failed",
                    extra={"access_code_id": str(access_code_id)},
                )
            logger.info(
                "notification_accepted",
                extra={
                    "notification_id": str(notification_id),
                    "access_code_id": str(access_code_id),
                    "attempt_number": attempt_number,
                    "provider_message_id": send_result.provider_message_id,
                },
            )
            return ProcessNotificationResult(
                status="accepted",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
                attempt_number=attempt_number,
            )

        if send_result.code is SendOutcomeCode.TEMPORARY_FAILURE:
            finished = send_result.occurred_at or self._clock.now()
            attempt.status = NotificationAttemptStatus.TEMPORARY_FAILURE.value
            attempt.finished_at = finished
            attempt.failure_code = send_result.failure_code or "temporary_failure"
            attempt.failure_type = "temporary"
            attempt.retryable = True
            attempt.retry_scheduled_at = finished + timedelta(
                seconds=self._settings.notification_retry_base_seconds * attempt_number
            )
            notification.status = NotificationStatus.TEMPORARY_FAILURE.value
            await self._session.commit()
            # OTP remains in Redis
            countdown = self._settings.notification_retry_base_seconds * attempt_number
            if access_code.expires_at <= self._clock.now() + timedelta(seconds=countdown):
                return ProcessNotificationResult(
                    status="temporary_failure_expired_window",
                    notification_id=str(notification_id),
                    access_code_id=str(access_code_id),
                    attempt_number=attempt_number,
                    should_retry=False,
                )
            return ProcessNotificationResult(
                status="temporary_failure",
                notification_id=str(notification_id),
                access_code_id=str(access_code_id),
                attempt_number=attempt_number,
                should_retry=True,
                retry_countdown_seconds=countdown,
            )

        # Permanent failure
        await self._apply_permanent_to_attempt(
            attempt=attempt,
            notification=notification,
            access_code=access_code,
            now=send_result.occurred_at or self._clock.now(),
            failure_code=send_result.failure_code or "permanent_failure",
            invalidate_code=True,
        )
        await self._session.commit()
        await self._otp_store.delete(access_code_id)
        return ProcessNotificationResult(
            status="permanent_failure",
            notification_id=str(notification_id),
            access_code_id=str(access_code_id),
            attempt_number=attempt_number,
        )

    async def _has_successful_attempt(self, notification_id: uuid.UUID) -> bool:
        count = (
            await self._session.execute(
                select(func.count())
                .select_from(NotificationAttempt)
                .where(
                    NotificationAttempt.notification_id == notification_id,
                    NotificationAttempt.status.in_(list(_SUCCESS_ATTEMPT)),
                )
            )
        ).scalar_one()
        return int(count) > 0

    async def _next_attempt_number(self, notification_id: uuid.UUID) -> int:
        current = (
            await self._session.execute(
                select(func.coalesce(func.max(NotificationAttempt.attempt_number), 0)).where(
                    NotificationAttempt.notification_id == notification_id
                )
            )
        ).scalar_one()
        return int(current) + 1

    async def _mark_notification_cancelled(
        self, notification: Notification, now: datetime, code: str
    ) -> None:
        notification.status = NotificationStatus.CANCELLED.value
        notification.cancelled_at = now
        notification.completed_at = now

    async def _finalize_permanent(
        self,
        *,
        notification: Notification,
        access_code: AccessCode,
        attempt_number: int,
        now: datetime,
        failure_code: str,
        invalidate_code: bool,
    ) -> None:
        attempt = NotificationAttempt(
            id=uuid.uuid4(),
            notification_id=notification.id,
            attempt_number=attempt_number,
            provider=getattr(self._sender, "provider_name", "unknown"),
            idempotency_key=f"notification:{notification.id}:attempt:{attempt_number}",
            status=NotificationAttemptStatus.PERMANENT_FAILURE.value,
            started_at=now,
            finished_at=now,
            failure_type="permanent",
            failure_code=failure_code,
            retryable=False,
        )
        self._session.add(attempt)
        await self._apply_permanent_to_attempt(
            attempt=attempt,
            notification=notification,
            access_code=access_code,
            now=now,
            failure_code=failure_code,
            invalidate_code=invalidate_code,
        )

    async def _apply_permanent_to_attempt(
        self,
        *,
        attempt: NotificationAttempt,
        notification: Notification,
        access_code: AccessCode,
        now: datetime,
        failure_code: str,
        invalidate_code: bool,
    ) -> None:
        attempt.status = NotificationAttemptStatus.PERMANENT_FAILURE.value
        attempt.finished_at = now
        attempt.failure_type = "permanent"
        attempt.failure_code = failure_code
        attempt.retryable = False
        notification.status = NotificationStatus.PERMANENT_FAILURE.value
        notification.completed_at = now
        if invalidate_code and access_code.status == AccessCodeStatus.ACTIVE.value:
            access_code.status = AccessCodeStatus.INVALIDATED.value
            access_code.invalidated_at = now
