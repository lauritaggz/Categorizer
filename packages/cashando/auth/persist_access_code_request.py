"""Transactional persistence of a LOGIN access-code request (Historia 1.1C).

Creates AccessCode (HMAC only), Notification, OutboxEvent, and AuditEvent.
Stores OTP only in Redis (SET NX + TTL) with PostgreSQL–Redis compensation.

Does not: HTTP, Celery publish, email send, NotificationAttempt, Session, or
duplicate LoginAttempt (1.1B already records ALLOWED as CODE_REQUESTED).
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from cashando.auth.decision import AccessCodeRequestDecision, AccessCodeRequestDecisionCode
from cashando.auth.otp_ephemeral_store import (
    EphemeralOtpStore,
    OtpPostgresCommitError,
    OtpRedisKeyExistsError,
    OtpRedisUnavailableError,
    commit_after_otp_set_nx,
)
from cashando.auth.persist_result import PersistAccessCodeResult, PersistAccessCodeResultCode
from cashando.config import Settings
from cashando.infrastructure.clock import Clock, SystemClock
from cashando.models.entities import (
    AccessCode,
    AuditEvent,
    Notification,
    OutboxEvent,
    UserEmail,
)
from cashando.models.enums import (
    AccessCodePurpose,
    AccessCodeStatus,
    ActorType,
    AuditResult,
    NotificationStatus,
    OutboxStatus,
    Priority,
)
from cashando.security.otp import generate_access_code, hash_access_code

logger = logging.getLogger(__name__)

NOTIFICATION_TYPE_ACCESS_CODE = "ACCESS_CODE"
NOTIFICATION_TEMPLATE_VERSION = "access_code.login.v1"
NOTIFICATION_TEMPLATE_ID = "access_code_login"
OUTBOX_EVENT_TYPE = "notification.send"
OUTBOX_AGGREGATE_TYPE = "notification"
AUDIT_EVENT_TYPE = "ACCESS_CODE_REQUESTED"
ENTITY_TYPE_ACCESS_CODE = "ACCESS_CODE"
REQUEST_CHANNEL_INTERNAL = "access_code_request_persist"

OtpGenerator = Callable[[], str]


class PersistAccessCodeRequestService:
    """Persist OTP request after an ALLOWED decision. Decoupled from FastAPI/Celery."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        otp_store: EphemeralOtpStore,
        clock: Clock | None = None,
        otp_generator: OtpGenerator | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._otp_store = otp_store
        self._clock = clock or SystemClock()
        self._otp_generator = otp_generator or generate_access_code

    async def execute(
        self,
        *,
        decision: AccessCodeRequestDecision,
        purpose: str = AccessCodePurpose.LOGIN.value,
        canonical_ip: str | None = None,
    ) -> PersistAccessCodeResult:
        if decision.code is not AccessCodeRequestDecisionCode.ALLOWED:
            return PersistAccessCodeResult(code=PersistAccessCodeResultCode.REJECTED_NOT_ALLOWED)

        if decision.user_id is None or decision.user_email_id is None:
            return PersistAccessCodeResult(code=PersistAccessCodeResultCode.REJECTED_MISSING_IDS)

        if purpose != AccessCodePurpose.LOGIN.value:
            return PersistAccessCodeResult(code=PersistAccessCodeResultCode.REJECTED_INVALID_PURPOSE)

        user_id = decision.user_id
        user_email_id = decision.user_email_id

        access_code_id = uuid.uuid4()
        notification_id = uuid.uuid4()
        outbox_event_id = uuid.uuid4()
        audit_event_id = uuid.uuid4()

        now = self._clock.now()
        ttl_seconds = self._settings.auth_otp_ttl_seconds
        expires_at = now + timedelta(seconds=ttl_seconds)

        otp = self._otp_generator()
        pepper = self._settings.otp_pepper.get_secret_value()
        code_hash = hash_access_code(
            code=otp,
            access_code_id=access_code_id,
            purpose=purpose,
            pepper=pepper,
            pepper_version=self._settings.otp_pepper_version,
        )
        # Drop local reference intent: never attach otp to returned objects.
        del pepper

        try:
            locked = await self._session.execute(
                select(UserEmail)
                .where(UserEmail.id == user_email_id)
                .with_for_update()
            )
            user_email = locked.scalar_one_or_none()
            if user_email is None:
                await self._session.rollback()
                return PersistAccessCodeResult(
                    code=PersistAccessCodeResultCode.INFRASTRUCTURE_ERROR,
                )

            await self._invalidate_active_login_codes(user_email_id=user_email_id, now=now)

            access_code = AccessCode(
                id=access_code_id,
                user_id=user_id,
                user_email_id=user_email_id,
                purpose=purpose,
                code_hash=code_hash,
                status=AccessCodeStatus.ACTIVE.value,
                attempt_count=0,
                max_attempts=5,
                expires_at=expires_at,
                sent_at=None,
                verified_at=None,
                invalidated_at=None,
                created_at=now,
                updated_at=now,
            )

            expires_in_minutes = max(1, ttl_seconds // 60)
            notification = Notification(
                id=notification_id,
                user_id=user_id,
                notification_type=NOTIFICATION_TYPE_ACCESS_CODE,
                priority=Priority.HIGH.value,
                recipient_user_email_id=user_email_id,
                related_entity_type=ENTITY_TYPE_ACCESS_CODE,
                related_entity_id=access_code_id,
                template_version=NOTIFICATION_TEMPLATE_VERSION,
                subject_data={"purpose": purpose},
                content_data={
                    "purpose": purpose,
                    "expires_in_minutes": expires_in_minutes,
                    "template_id": NOTIFICATION_TEMPLATE_ID,
                },
                status=NotificationStatus.PENDING.value,
                scheduled_at=now,
            )

            outbox = OutboxEvent(
                id=outbox_event_id,
                event_type=OUTBOX_EVENT_TYPE,
                aggregate_type=OUTBOX_AGGREGATE_TYPE,
                aggregate_id=notification_id,
                payload_safe={
                    "notification_id": str(notification_id),
                    "access_code_id": str(access_code_id),
                },
                status=OutboxStatus.PENDING.value,
                available_at=now,
            )

            audit = AuditEvent(
                id=audit_event_id,
                user_id=user_id,
                actor_type=ActorType.USER.value,
                actor_id=user_id,
                session_id=None,
                event_type=AUDIT_EVENT_TYPE,
                entity_type=ENTITY_TYPE_ACCESS_CODE,
                entity_id=access_code_id,
                result=AuditResult.SUCCESS.value,
                ip_address=canonical_ip,
                metadata_safe={
                    "purpose": purpose,
                    "channel": REQUEST_CHANNEL_INTERNAL,
                },
                occurred_at=now,
            )

            self._session.add_all([access_code, notification, outbox, audit])
            await self._session.flush()

            # LoginAttempt: owned by 1.1B decision service for ALLOWED (CODE_REQUESTED).
            # Do not insert a second row here — avoids double-counting PG rate-limit fallback.

            await commit_after_otp_set_nx(
                session=self._session,
                otp_store=self._otp_store,
                access_code_id=access_code_id,
                otp=otp,
                ttl_seconds=ttl_seconds,
            )
        except OtpRedisUnavailableError:
            logger.warning("auth_persist_access_code_redis_unavailable")
            return PersistAccessCodeResult(code=PersistAccessCodeResultCode.REDIS_UNAVAILABLE)
        except OtpRedisKeyExistsError:
            logger.warning(
                "auth_persist_access_code_redis_key_exists",
                extra={"access_code_id": str(access_code_id)},
            )
            return PersistAccessCodeResult(code=PersistAccessCodeResultCode.REDIS_KEY_EXISTS)
        except OtpPostgresCommitError:
            logger.exception("auth_persist_access_code_commit_failed")
            return PersistAccessCodeResult(code=PersistAccessCodeResultCode.INFRASTRUCTURE_ERROR)
        except IntegrityError:
            await self._session.rollback()
            # SET NX has not run yet when IntegrityError comes from flush.
            logger.warning("auth_persist_access_code_unique_violation")
            return PersistAccessCodeResult(code=PersistAccessCodeResultCode.CONCURRENCY_CONFLICT)
        except SQLAlchemyError:
            await self._session.rollback()
            logger.exception("auth_persist_access_code_sqlalchemy_error")
            return PersistAccessCodeResult(code=PersistAccessCodeResultCode.INFRASTRUCTURE_ERROR)

        return PersistAccessCodeResult(
            code=PersistAccessCodeResultCode.CREATED,
            access_code_id=access_code_id,
            notification_id=notification_id,
            outbox_event_id=outbox_event_id,
            expires_at=expires_at,
        )

    async def _invalidate_active_login_codes(
        self,
        *,
        user_email_id: uuid.UUID,
        now: datetime,
    ) -> None:
        """Invalidate ACTIVE LOGIN codes for this email. No physical deletes.

        Model has ``invalidated_at`` but no invalidation-reason column (DEC-AUTH-010).
        """
        await self._session.execute(
            update(AccessCode)
            .where(
                AccessCode.user_email_id == user_email_id,
                AccessCode.purpose == AccessCodePurpose.LOGIN.value,
                AccessCode.status == AccessCodeStatus.ACTIVE.value,
            )
            .values(
                status=AccessCodeStatus.INVALIDATED.value,
                invalidated_at=now,
                updated_at=now,
            )
        )
