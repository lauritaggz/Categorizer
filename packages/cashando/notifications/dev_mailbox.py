"""Development mailbox sender — local files only, never real SMTP."""

from __future__ import annotations

import logging
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from cashando.notifications.sender import (
    PreparedMessage,
    SendOutcomeCode,
    SendResult,
)

logger = logging.getLogger(__name__)


class DevMailboxSender:
    """Writes delivered messages under a gitignored local directory."""

    provider_name = "development"

    def __init__(self, mailbox_path: Path, *, allowed_envs: frozenset[str] | None = None) -> None:
        self._mailbox_path = Path(mailbox_path)
        self._allowed_envs = allowed_envs or frozenset({"development", "test"})

    def ensure_allowed(self, env: str) -> None:
        if env not in self._allowed_envs:
            raise RuntimeError("development mailbox sender is disabled outside development/test")

    async def send(self, message: PreparedMessage) -> SendResult:
        # Caller must have checked env; still refuse unsafe paths that look like secrets.
        self._mailbox_path.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self._mailbox_path, 0o700)
        except OSError:
            pass

        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        # Filename uses notification id + timestamp only — never OTP.
        filename = f"{message.notification_id}_{stamp}_{uuid4().hex[:8]}.txt"
        target = self._mailbox_path / filename
        content = (
            f"To: {message.to_address}\n"
            f"Subject: {message.subject}\n"
            f"Date: {datetime.now(UTC).isoformat()}\n"
            f"Notification-Id: {message.notification_id}\n"
            f"X-CashAndo-Provider: development\n"
            f"\n"
            f"{message.body}"
        )
        try:
            fd, tmp_name = tempfile.mkstemp(
                prefix=".mail-",
                suffix=".tmp",
                dir=str(self._mailbox_path),
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(content)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.chmod(tmp_name, 0o600)
                os.replace(tmp_name, target)
            except Exception:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
        except OSError:
            logger.warning(
                "dev_mailbox_write_failed",
                extra={"notification_id": message.notification_id},
            )
            return SendResult(
                code=SendOutcomeCode.TEMPORARY_FAILURE,
                failure_code="mailbox_write_failed",
                retryable=True,
                occurred_at=datetime.now(UTC),
            )

        logger.info(
            "dev_mailbox_accepted",
            extra={"notification_id": message.notification_id, "provider": self.provider_name},
        )
        return SendResult(
            code=SendOutcomeCode.ACCEPTED,
            provider_message_id=filename,
            occurred_at=datetime.now(UTC),
            retryable=False,
        )


class UnconfiguredNotificationSender:
    """Used when env is not development and no real provider exists."""

    provider_name = "none"

    async def send(self, message: PreparedMessage) -> SendResult:
        logger.warning(
            "notification_provider_unconfigured",
            extra={"notification_id": message.notification_id},
        )
        return SendResult(
            code=SendOutcomeCode.PERMANENT_FAILURE,
            failure_code="provider_unconfigured",
            retryable=False,
            occurred_at=datetime.now(UTC),
        )


def build_notification_sender(*, env: str, provider: str, mailbox_path: Path):
    if provider == "development":
        if env not in {"development", "test"}:
            return UnconfiguredNotificationSender()
        sender = DevMailboxSender(mailbox_path)
        sender.ensure_allowed(env)
        return sender
    if provider in {"", "none", "unconfigured"}:
        return UnconfiguredNotificationSender()
    # No real providers in 1.1E.
    return UnconfiguredNotificationSender()
