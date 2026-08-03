"""Unit tests for notification templates and senders (Historia 1.1E)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr

from cashando.config import Settings
from cashando.notifications.access_code_template import compose_access_code_message
from cashando.notifications.dev_mailbox import (
    DevMailboxSender,
    UnconfiguredNotificationSender,
    build_notification_sender,
)
from cashando.notifications.memory_sender import InMemoryNotificationSender
from cashando.notifications.sender import SendOutcomeCode


def test_compose_access_code_message() -> None:
    msg = compose_access_code_message(
        to_address="user@example.com",
        otp="123456",
        expires_in_minutes=10,
        notification_id="nid-1",
    )
    assert msg.subject == "Tu código de acceso a CashAndo"
    assert "123456" in msg.body
    assert "10 minutos" in msg.body
    assert "123456" not in repr(msg)


def test_compose_rejects_bad_otp() -> None:
    with pytest.raises(ValueError):
        compose_access_code_message(
            to_address="a@b.com",
            otp="12",
            expires_in_minutes=10,
            notification_id="x",
        )


@pytest.mark.asyncio
async def test_dev_mailbox_writes_file_without_otp_in_name(tmp_path: Path) -> None:
    sender = DevMailboxSender(tmp_path)
    sender.ensure_allowed("development")
    msg = compose_access_code_message(
        to_address="user@example.com",
        otp="654321",
        expires_in_minutes=10,
        notification_id="11111111-1111-1111-1111-111111111111",
    )
    result = await sender.send(msg)
    assert result.code is SendOutcomeCode.ACCEPTED
    assert result.provider_message_id is not None
    assert "654321" not in result.provider_message_id
    files = list(tmp_path.glob("*.txt"))
    assert len(files) == 1
    assert "654321" not in files[0].name
    content = files[0].read_text(encoding="utf-8")
    assert "654321" in content
    assert "Notification-Id:" in content


def test_dev_mailbox_blocked_outside_development(tmp_path: Path) -> None:
    sender = DevMailboxSender(tmp_path)
    with pytest.raises(RuntimeError):
        sender.ensure_allowed("production")


@pytest.mark.asyncio
async def test_unconfigured_sender_permanent() -> None:
    sender = UnconfiguredNotificationSender()
    msg = compose_access_code_message(
        to_address="a@example.com",
        otp="111111",
        expires_in_minutes=10,
        notification_id="n1",
    )
    result = await sender.send(msg)
    assert result.code is SendOutcomeCode.PERMANENT_FAILURE
    assert result.failure_code == "provider_unconfigured"


def test_build_sender_production_blocks_dev_provider(tmp_path: Path) -> None:
    sender = build_notification_sender(
        env="production",
        provider="development",
        mailbox_path=tmp_path,
    )
    assert isinstance(sender, UnconfiguredNotificationSender)


@pytest.mark.asyncio
async def test_memory_sender_records_message() -> None:
    sender = InMemoryNotificationSender()
    msg = compose_access_code_message(
        to_address="a@example.com",
        otp="222222",
        expires_in_minutes=10,
        notification_id="n2",
    )
    result = await sender.send(msg)
    assert result.code is SendOutcomeCode.ACCEPTED
    assert len(sender.messages) == 1


def test_gitignore_covers_dev_mailbox() -> None:
    gitignore = Path(".gitignore").read_text(encoding="utf-8")
    assert "storage/temporary/dev-mailbox" in gitignore or "storage/temporary/*" in gitignore


def test_settings_notification_defaults() -> None:
    settings = Settings(
        otp_pepper=SecretStr("unit-test-pepper-not-secret-key"),
        secret_key="development-only",
    )
    assert settings.notification_provider == "development"
    assert settings.outbox_batch_size == 50
    assert settings.notification_max_attempts == 3
