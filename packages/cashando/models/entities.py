from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, Enum as SAEnum, ForeignKey, Index,
    Integer, Numeric, SmallInteger, String, Text, UniqueConstraint, false, text, true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON, Uuid

from cashando.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from cashando.models.enums import *  # noqa: F401,F403

JSONType = JSON().with_variant(JSONB, "postgresql")


def enum_col(enum_class):
    return SAEnum(
        enum_class,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        length=max(len(item.value) for item in enum_class),
        name=f"enum_{enum_class.__name__.lower()}",
    )



class User(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Cuenta principal del usuario y raíz de propiedad de los datos."""
    __tablename__ = "users"
    status: Mapped[str] = mapped_column(enum_col(UserStatus), nullable=False, index=True, default=UserStatus.PENDING_VERIFICATION, server_default=UserStatus.PENDING_VERIFICATION.value)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, unique=False, index=False, default='America/Santiago')
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class UserEmail(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Correos principal, recuperación e históricos del usuario."""
    __tablename__ = "user_emails"
    __table_args__ = (
        Index("uq_user_email_one_primary_active", "user_id", unique=True, postgresql_where=text("email_type = 'PRIMARY' AND status NOT IN ('REPLACED', 'DELETED')")),
        Index("uq_user_email_one_recovery_active", "user_id", unique=True, postgresql_where=text("email_type = 'RECOVERY' AND status NOT IN ('REPLACED', 'DELETED')")),
        Index("uq_primary_email_globally_active", "normalized_address", unique=True, postgresql_where=text("email_type = 'PRIMARY' AND status NOT IN ('REPLACED', 'DELETED')")),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    email_address: Mapped[str] = mapped_column(String(320), nullable=False, unique=False, index=False)
    normalized_address: Mapped[str] = mapped_column(String(320), nullable=False, unique=False, index=True)
    email_type: Mapped[str] = mapped_column(enum_col(EmailType), nullable=False, index=True)
    status: Mapped[str] = mapped_column(enum_col(EmailStatus), nullable=False, index=True, default=EmailStatus.PENDING_VERIFICATION, server_default=EmailStatus.PENDING_VERIFICATION.value)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    verification_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_delivery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_bounce_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    bounce_type: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=False, index=False, default=None)
    replaced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class AccessCode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Código temporal de seis dígitos almacenado mediante hash.

    Semántica temporal:
    - ``created_at``: generación / solicitud.
    - ``sent_at``: envío aceptado por el canal (NULL hasta entonces).
    """
    __tablename__ = "access_codes"
    __table_args__ = (
        Index(
            "uq_access_codes_one_active_per_email_purpose",
            "user_email_id",
            "purpose",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    user_email_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_emails.id", ondelete="CASCADE"), nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(enum_col(AccessCodePurpose), nullable=False, index=True)
    code_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(AccessCodeStatus), nullable=False, index=True, default=AccessCodeStatus.ACTIVE, server_default=AccessCodeStatus.ACTIVE.value)
    attempt_count: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    max_attempts: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=5, server_default=text("5"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class Session(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Sesiones autenticadas por dispositivo."""
    __tablename__ = "sessions"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    status: Mapped[str] = mapped_column(enum_col(SessionStatus), nullable=False, index=True, default=SessionStatus.ACTIVE, server_default=SessionStatus.ACTIVE.value)
    device_name: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=False, index=False, default=None)
    browser_name: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    operating_system: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=False, default=None)
    approximate_location: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=False, index=False, default=None)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    revocation_reason: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=False, index=False, default=None)
    sensitive_verification_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class LoginAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Intentos de autenticación y límites de abuso."""
    __tablename__ = "login_attempts"
    email_address_normalized: Mapped[str] = mapped_column(String(320), nullable=False, unique=False, index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=True, default=None)
    result: Mapped[str] = mapped_column(enum_col(LoginAttemptResult), nullable=False, index=True)
    failure_reason: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=False, index=False, default=None)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AccountRecovery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Proceso de recuperación cuando se pierde acceso al correo principal."""
    __tablename__ = "account_recoveries"
    __table_args__ = (
        Index("uq_account_recovery_active", "user_id", unique=True, postgresql_where=text("status IN ('REQUESTED', 'VERIFYING', 'APPROVED')")),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recovery_method: Mapped[str] = mapped_column(enum_col(RecoveryMethod), nullable=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(RecoveryStatus), nullable=False, index=True, default=RecoveryStatus.REQUESTED, server_default=RecoveryStatus.REQUESTED.value)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    new_primary_email_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("user_emails.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    support_reference: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=False, index=False, default=None)


class Bank(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Catálogo de bancos compatibles."""
    __tablename__ = "banks"
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, unique=False, index=False)
    short_name: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(BankStatus), nullable=False, index=True, default=BankStatus.PLANNED, server_default=BankStatus.PLANNED.value)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, unique=False, index=False, default='CL')
    supports_email_statements: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    supported_account_types: Mapped[dict[str, Any] | list[Any]] = mapped_column(JSONType, nullable=False, default=list)
    forwarding_instructions: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    support_message: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class BankAccountType(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Catálogo normalizado de tipos de cuenta."""
    __tablename__ = "bank_account_types"
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    eligible_for_mvp: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())


class BankAccount(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Cuenta bancaria registrada por el usuario; no contiene credenciales de banca en línea."""
    __tablename__ = "bank_accounts"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("banks.id", ondelete="RESTRICT"), nullable=False, index=True)
    declared_account_type_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_account_types.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    detected_account_type_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_account_types.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    custom_name: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=False, index=False, default=None)
    partial_identifier: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=False, index=False, default=None)
    status: Mapped[str] = mapped_column(enum_col(BankAccountStatus), nullable=False, index=True, default=BankAccountStatus.PENDING_FIRST_STATEMENT, server_default=BankAccountStatus.PENDING_FIRST_STATEMENT.value)
    confirmation_status: Mapped[str] = mapped_column(enum_col(ConfirmationStatus), nullable=False, index=True, default=ConfirmationStatus.UNCONFIRMED, server_default=ConfirmationStatus.UNCONFIRMED.value)
    first_expected_period: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    last_expected_period: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    first_statement_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_statement_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class BankAccountIdentifier(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Identificadores parciales para asociar cartolas sin guardar el número completo."""
    __tablename__ = "bank_account_identifiers"
    __table_args__ = (
        UniqueConstraint("bank_account_id", "identifier_type", "normalized_value", name="uq_bank_account_identifier_value"),
    )
    bank_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    identifier_type: Mapped[str] = mapped_column(enum_col(IdentifierType), nullable=False, index=False)
    normalized_value: Mapped[str] = mapped_column(String(160), nullable=False, unique=False, index=False)
    masked_value: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    source: Mapped[str] = mapped_column(enum_col(IdentifierSource), nullable=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(IdentifierStatus), nullable=False, index=True, default=IdentifierStatus.ACTIVE, server_default=IdentifierStatus.ACTIVE.value)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class StatementCredential(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Clave cifrada para abrir cartolas PDF, nunca credencial bancaria."""
    __tablename__ = "statement_credentials"
    __table_args__ = (
        Index("uq_statement_credential_remembered_active", "bank_account_id", unique=True, postgresql_where=text("storage_scope = 'REMEMBERED' AND status NOT IN ('DELETED')")),
    )
    bank_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    encrypted_value: Mapped[str] = mapped_column(Text, nullable=False)
    encryption_key_version: Mapped[str] = mapped_column(String(40), nullable=False, unique=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(CredentialStatus), nullable=False, index=True, default=CredentialStatus.UNVERIFIED, server_default=CredentialStatus.UNVERIFIED.value)
    storage_scope: Mapped[str] = mapped_column(enum_col(CredentialScope), nullable=False, index=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_successful_use_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_failed_use_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class CredentialAccessEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Auditoría específica de operaciones sensibles sobre claves de PDF."""
    __tablename__ = "credential_access_events"
    statement_credential_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("statement_credentials.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    action: Mapped[str] = mapped_column(enum_col(CredentialAction), nullable=False, index=False)
    actor_type: Mapped[str] = mapped_column(enum_col(ActorType), nullable=False, index=False)
    result: Mapped[str] = mapped_column(enum_col(AuditResult), nullable=False, index=False)
    reason: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=False, index=False, default=None)


class BankAccountStatusHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Historial inmutable de cambios de estado de una cuenta."""
    __tablename__ = "bank_account_status_history"
    bank_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_status: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=False, default=None)
    new_status: Mapped[str] = mapped_column(String(64), nullable=False, unique=False, index=False)
    reason: Mapped[str] = mapped_column(String(100), nullable=False, unique=False, index=False)
    actor_type: Mapped[str] = mapped_column(enum_col(ActorType), nullable=False, index=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=False, default=None)


class AccountAssociationDecision(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Decisión automática o manual para asociar una cartola a una cuenta."""
    __tablename__ = "account_association_decisions"
    statement_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("statements.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    bank_account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    decision_type: Mapped[str] = mapped_column(enum_col(AssociationDecisionType), nullable=False, index=False)
    confidence_level: Mapped[str | None] = mapped_column(enum_col(ConfidenceLevel), nullable=True, index=False, default=None)
    reason: Mapped[str] = mapped_column(String(160), nullable=False, unique=False, index=False)
    remember_for_future: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)


class InboundEmail(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Mensaje recibido por la dirección central."""
    __tablename__ = "inbound_emails"
    __table_args__ = (
        UniqueConstraint("provider", "provider_message_id", name="uq_inbound_email_provider_message"),
    )
    provider: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    provider_message_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=False, index=False)
    provider_thread_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=True, default=None)
    sender_address: Mapped[str] = mapped_column(String(320), nullable=False, unique=False, index=True)
    recipient_address: Mapped[str] = mapped_column(String(320), nullable=False, unique=False, index=False)
    subject_normalized: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=False, default=None)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    user_email_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("user_emails.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    email_type: Mapped[str] = mapped_column(enum_col(InboundEmailType), nullable=False, index=True, default=InboundEmailType.UNKNOWN, server_default=InboundEmailType.UNKNOWN.value)
    status: Mapped[str] = mapped_column(enum_col(InboundEmailStatus), nullable=False, index=True, default=InboundEmailStatus.RECEIVED, server_default=InboundEmailStatus.RECEIVED.value)
    attachment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    accepted_pdf_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    rejected_attachment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    raw_email_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class InboundAttachment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Archivo individual adjunto; el contenido vive en almacenamiento temporal."""
    __tablename__ = "inbound_attachments"
    __table_args__ = (
        Index("ix_attachment_user_hash", "user_id", "sha256_hash"),
    )
    inbound_email_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inbound_emails.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    provider_attachment_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=False, default=None)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=False, default=None)
    normalized_filename: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=False, default=None)
    mime_type_declared: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=False, index=False, default=None)
    mime_type_detected: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=False, index=False, default=None)
    file_extension: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=False, index=False, default=None)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=True, default=None)
    storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True, unique=False, index=False, default=None)
    status: Mapped[str] = mapped_column(enum_col(AttachmentStatus), nullable=False, index=True, default=AttachmentStatus.RECEIVED, server_default=AttachmentStatus.RECEIVED.value)
    validation_result: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=False, index=False, default=None)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class StatementFormat(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Formato conocido de cartola y versión del parser."""
    __tablename__ = "statement_formats"
    __table_args__ = (
        UniqueConstraint("bank_id", "format_code", "format_version", name="uq_statement_format_version"),
    )
    bank_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("banks.id", ondelete="RESTRICT"), nullable=False, index=True)
    bank_account_type_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_account_types.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    format_code: Mapped[str] = mapped_column(String(100), nullable=False, unique=False, index=False)
    format_version: Mapped[str] = mapped_column(String(40), nullable=False, unique=False, index=False)
    parser_version: Mapped[str] = mapped_column(String(40), nullable=False, unique=False, index=False)
    detection_signals: Mapped[dict[str, Any] | list[Any]] = mapped_column(JSONType, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(enum_col(StatementFormatStatus), nullable=False, index=True, default=StatementFormatStatus.ACTIVE, server_default=StatementFormatStatus.ACTIVE.value)
    last_successful_test_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class Statement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registro permanente de una cartola, independiente de la vida del PDF original."""
    __tablename__ = "statements"
    __table_args__ = (
        UniqueConstraint("inbound_attachment_id", name="uq_statement_attachment"),
        Index("ix_statement_user_hash", "user_id", "file_hash"),
        CheckConstraint("statement_period_month IS NULL OR statement_period_month BETWEEN 1 AND 12", name="statement_period_month_range"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    inbound_attachment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inbound_attachments.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    detected_bank_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("banks.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    detected_format_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("statement_formats.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    detected_account_type_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_account_types.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    statement_period_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=None)
    statement_period_month: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=None)
    period_start_date: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    period_end_date: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    partial_account_identifier: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=False, index=False, default=None)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True, unique=False, index=False, default=None)
    status: Mapped[str] = mapped_column(enum_col(StatementStatus), nullable=False, index=True, default=StatementStatus.RECEIVED, server_default=StatementStatus.RECEIVED.value)
    processing_priority: Mapped[str] = mapped_column(enum_col(ProcessingPriority), nullable=False, index=False, default=ProcessingPriority.NORMAL, server_default=ProcessingPriority.NORMAL.value)
    movement_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=False, index=True)
    content_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=False, index=True, default=None)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    queued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    processing_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    included_in_report_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    file_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    file_deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=True, default=None)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)


class ProcessingAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Cada intento técnico e idempotente de procesar una cartola."""
    __tablename__ = "processing_attempts"
    __table_args__ = (
        UniqueConstraint("statement_id", "attempt_number", name="uq_processing_attempt_number"),
        Index("uq_processing_attempt_active", "statement_id", unique=True, postgresql_where=text("status = 'STARTED'")),
    )
    statement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("statements.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    task_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=True, default=None)
    worker_name: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=False, index=False, default=None)
    parser_version: Mapped[str | None] = mapped_column(String(40), nullable=True, unique=False, index=False, default=None)
    status: Mapped[str] = mapped_column(enum_col(ProcessingAttemptStatus), nullable=False, index=True, default=ProcessingAttemptStatus.STARTED, server_default=ProcessingAttemptStatus.STARTED.value)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    error_type: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    safe_error_message: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    retryable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    retry_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class StatementDetection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Resultado trazable de detección de banco, formato, cuenta y período."""
    __tablename__ = "statement_detections"
    statement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("statements.id", ondelete="CASCADE"), nullable=False, index=True)
    processing_attempt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("processing_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    detected_bank_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("banks.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    detected_format_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("statement_formats.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    detected_account_type_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_account_types.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    partial_identifier: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=False, index=False, default=None)
    period_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=None)
    period_month: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=None)
    confidence_level: Mapped[str] = mapped_column(enum_col(ConfidenceLevel), nullable=False, index=False)
    detection_method: Mapped[str] = mapped_column(enum_col(DetectionMethod), nullable=False, index=False)


class StatementValidation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Validaciones por etapa del archivo y de la extracción."""
    __tablename__ = "statement_validations"
    statement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("statements.id", ondelete="CASCADE"), nullable=False, index=True)
    processing_attempt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("processing_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    validation_type: Mapped[str] = mapped_column(enum_col(ValidationType), nullable=False, index=False)
    result: Mapped[str] = mapped_column(enum_col(ValidationResult), nullable=False, index=False)
    severity: Mapped[str] = mapped_column(enum_col(Severity), nullable=False, index=False)
    code: Mapped[str] = mapped_column(String(100), nullable=False, unique=False, index=False)
    details_safe: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)


class TemporaryFileDeletion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Eliminación verificable de archivos temporales."""
    __tablename__ = "temporary_file_deletions"
    inbound_attachment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inbound_attachments.id", ondelete="CASCADE"), nullable=False, index=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(DeletionJobStatus), nullable=False, index=True, default=DeletionJobStatus.SCHEDULED, server_default=DeletionJobStatus.SCHEDULED.value)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_error_code: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)


class Category(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Catálogo central de categorías y subcategorías."""
    __tablename__ = "categories"
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    parent_category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    status: Mapped[str] = mapped_column(enum_col(CategoryStatus), nullable=False, index=True, default=CategoryStatus.ACTIVE, server_default=CategoryStatus.ACTIVE.value)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    is_special: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())


class Counterparty(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Comercio, servicio, persona o cuenta propia normalizada."""
    __tablename__ = "counterparties"
    __table_args__ = (
        Index("ix_counterparty_scope_owner_name", "scope", "owner_user_id", "normalized_name"),
    )
    scope: Mapped[str] = mapped_column(enum_col(CounterpartyScope), nullable=False, index=True)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=False, index=False)
    counterparty_type: Mapped[str] = mapped_column(enum_col(CounterpartyType), nullable=False, index=False)
    default_category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    status: Mapped[str] = mapped_column(enum_col(CategoryStatus), nullable=False, index=True, default=CategoryStatus.ACTIVE, server_default=CategoryStatus.ACTIVE.value)


class CounterpartyAlias(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Variantes controladas de nombres de contrapartes."""
    __tablename__ = "counterparty_aliases"
    counterparty_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("counterparties.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("banks.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    match_type: Mapped[str] = mapped_column(enum_col(MatchType), nullable=False, index=False)
    normalized_pattern: Mapped[str] = mapped_column(String(255), nullable=False, unique=False, index=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100, server_default=text("100"))
    status: Mapped[str] = mapped_column(enum_col(CategoryStatus), nullable=False, index=True, default=CategoryStatus.ACTIVE, server_default=CategoryStatus.ACTIVE.value)


class ClassificationRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Regla determinística, versionada y trazable de clasificación."""
    __tablename__ = "classification_rules"
    rule_type: Mapped[str] = mapped_column(enum_col(RuleType), nullable=False, index=True)
    scope: Mapped[str] = mapped_column(enum_col(RuleScope), nullable=False, index=True)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    bank_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("banks.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    bank_account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    counterparty_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("counterparties.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100, server_default=text("100"))
    status: Mapped[str] = mapped_column(enum_col(RuleStatus), nullable=False, index=True, default=RuleStatus.ACTIVE, server_default=RuleStatus.ACTIVE.value)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    supersedes_rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("classification_rules.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    authorized_by_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    created_from_correction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("correction_instructions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    application_scope: Mapped[str] = mapped_column(enum_col(RuleApplicationScope), nullable=False, index=False, default=RuleApplicationScope.CURRENT_PERIOD_AND_FUTURE, server_default=RuleApplicationScope.CURRENT_PERIOD_AND_FUTURE.value)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class RuleCondition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Condición evaluable de una regla."""
    __tablename__ = "rule_conditions"
    classification_rule_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("classification_rules.id", ondelete="CASCADE"), nullable=False, index=True)
    field_name: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    operator: Mapped[str] = mapped_column(enum_col(RuleOperator), nullable=False, index=False)
    comparison_value: Mapped[dict[str, Any] | list[Any]] = mapped_column(JSONType, nullable=False)
    condition_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class RuleAction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Efecto producido cuando una regla coincide."""
    __tablename__ = "rule_actions"
    classification_rule_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("classification_rules.id", ondelete="CASCADE"), nullable=False, index=True)
    movement_type: Mapped[str | None] = mapped_column(enum_col(MovementType), nullable=True, index=False, default=None)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    counterparty_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("counterparties.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    spending_treatment: Mapped[str | None] = mapped_column(enum_col(SpendingTreatment), nullable=True, index=False, default=None)
    requires_confirmation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())


class Movement(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Hecho bancario extraído; los datos originales no se sobrescriben por la clasificación."""
    __tablename__ = "movements"
    __table_args__ = (
        UniqueConstraint("statement_id", "source_sequence", name="uq_movement_statement_sequence"),
        Index("ix_movement_period_date", "monthly_period_id", "booking_date"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    statement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("statements.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    monthly_period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("monthly_periods.id", ondelete="CASCADE"), nullable=False, index=True)
    source_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    source_operation_id: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=False, index=False, default=None)
    source_row_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False, unique=False, index=False)
    booking_date: Mapped[date] = mapped_column(Date, nullable=False)
    value_date: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    original_description: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_description: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, unique=False, index=False)
    direction: Mapped[str] = mapped_column(enum_col(MovementDirection), nullable=False, index=True)
    balance_after: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True, default=None)
    bank_operation_code: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=True, default=None)
    raw_operation_type: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)


class MovementClassification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Interpretación vigente de un movimiento."""
    __tablename__ = "movement_classifications"
    __table_args__ = (
        UniqueConstraint("movement_id", name="uq_movement_current_classification"),
    )
    movement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("movements.id", ondelete="CASCADE"), nullable=False, index=True)
    movement_type: Mapped[str] = mapped_column(enum_col(MovementType), nullable=False, index=False)
    classification_status: Mapped[str] = mapped_column(enum_col(ClassificationStatus), nullable=False, index=False)
    spending_treatment: Mapped[str] = mapped_column(enum_col(SpendingTreatment), nullable=False, index=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    counterparty_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("counterparties.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    applied_rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("classification_rules.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    transfer_match_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transfer_matches.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    confidence_level: Mapped[str] = mapped_column(enum_col(ConfidenceLevel), nullable=False, index=False)
    classification_source: Mapped[str] = mapped_column(enum_col(ClassificationSource), nullable=False, index=False)
    requires_user_action: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    classified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class MovementClassificationHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Historial inmutable de reclasificaciones."""
    __tablename__ = "movement_classification_history"
    movement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("movements.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_type: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=False, default=None)
    new_type: Mapped[str] = mapped_column(String(64), nullable=False, unique=False, index=False)
    previous_category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    new_category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    previous_spending_treatment: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=False, index=False, default=None)
    new_spending_treatment: Mapped[str] = mapped_column(String(32), nullable=False, unique=False, index=False)
    previous_counterparty_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("counterparties.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    new_counterparty_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("counterparties.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    classification_rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("classification_rules.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    correction_instruction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("correction_instructions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    transfer_match_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transfer_matches.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    change_source: Mapped[str] = mapped_column(enum_col(ClassificationSource), nullable=False, index=False)
    actor_type: Mapped[str] = mapped_column(enum_col(ActorType), nullable=False, index=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=False, default=None)


class TransferMatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Relación sugerida o confirmada entre movimientos de cuentas propias."""
    __tablename__ = "transfer_matches"
    __table_args__ = (
        UniqueConstraint("outgoing_movement_id", "incoming_movement_id", name="uq_transfer_match_pair"),
        CheckConstraint("outgoing_movement_id <> incoming_movement_id", name="transfer_match_distinct_movements"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    outgoing_movement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("movements.id", ondelete="CASCADE"), nullable=False, index=True)
    incoming_movement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("movements.id", ondelete="CASCADE"), nullable=False, index=True)
    match_status: Mapped[str] = mapped_column(enum_col(TransferMatchStatus), nullable=False, index=True, default=TransferMatchStatus.SUGGESTED, server_default=TransferMatchStatus.SUGGESTED.value)
    match_level: Mapped[str] = mapped_column(enum_col(ConfidenceLevel), nullable=False, index=False)
    match_method: Mapped[str] = mapped_column(enum_col(TransferMatchMethod), nullable=False, index=False)
    amount_difference: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"), server_default=text("0"))
    date_difference_days: Mapped[int] = mapped_column(Integer, nullable=False)
    confirmed_by_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class CorrectionRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Lote de instrucciones de corrección recibido por web o correo."""
    __tablename__ = "correction_requests"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(enum_col(CorrectionChannel), nullable=False, index=False)
    inbound_email_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("inbound_emails.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    report_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("reports.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    report_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("report_versions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    status: Mapped[str] = mapped_column(enum_col(CorrectionRequestStatus), nullable=False, index=True, default=CorrectionRequestStatus.RECEIVED, server_default=CorrectionRequestStatus.RECEIVED.value)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class CorrectionInstruction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Instrucción individual determinísticamente interpretada."""
    __tablename__ = "correction_instructions"
    correction_request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("correction_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    movement_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("movements.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    reference_code: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=False, index=True, default=None)
    original_instruction: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    normalized_command: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=False, default=None)
    requested_movement_type: Mapped[str | None] = mapped_column(enum_col(MovementType), nullable=True, index=False, default=None)
    requested_category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    requested_spending_treatment: Mapped[str | None] = mapped_column(enum_col(SpendingTreatment), nullable=True, index=False, default=None)
    requested_scope: Mapped[str] = mapped_column(enum_col(CorrectionScope), nullable=False, index=False, default=CorrectionScope.CURRENT_MOVEMENT_ONLY, server_default=CorrectionScope.CURRENT_MOVEMENT_ONLY.value)
    status: Mapped[str] = mapped_column(enum_col(CorrectionInstructionStatus), nullable=False, index=True, default=CorrectionInstructionStatus.RECEIVED, server_default=CorrectionInstructionStatus.RECEIVED.value)
    failure_reason: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=False, index=False, default=None)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class MonthlyPeriod(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Mes financiero único de un usuario."""
    __tablename__ = "monthly_periods"
    __table_args__ = (
        UniqueConstraint("user_id", "year", "month", name="uq_monthly_period_user_month"),
        CheckConstraint("month BETWEEN 1 AND 12", name="monthly_period_month_range"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    month: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, unique=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(MonthlyPeriodStatus), nullable=False, index=True, default=MonthlyPeriodStatus.WAITING_FOR_STATEMENTS, server_default=MonthlyPeriodStatus.WAITING_FOR_STATEMENTS.value)
    completeness_status: Mapped[str] = mapped_column(enum_col(CompletenessStatus), nullable=False, index=True, default=CompletenessStatus.NO_DATA, server_default=CompletenessStatus.NO_DATA.value)
    collection_window_starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    first_reminder_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    final_reminder_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    scheduled_close_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ready_for_consolidation_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    initially_closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_reopened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_consolidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PeriodExpectedAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Fotografía histórica de las cuentas esperadas en el período."""
    __tablename__ = "period_expected_accounts"
    __table_args__ = (
        UniqueConstraint("monthly_period_id", "bank_account_id", name="uq_period_expected_account"),
    )
    monthly_period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("monthly_periods.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    expectation_status: Mapped[str] = mapped_column(enum_col(ExpectedAccountStatus), nullable=False, index=True, default=ExpectedAccountStatus.EXPECTED, server_default=ExpectedAccountStatus.EXPECTED.value)
    expectation_reason: Mapped[str] = mapped_column(enum_col(ExpectationReason), nullable=False, index=False)
    expected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    statement_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("statements.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    excluded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    exclusion_reason: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=False, index=False, default=None)
    reminder_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    last_reminder_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class PeriodStatement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Participación operacional de una cartola en un período."""
    __tablename__ = "period_statements"
    __table_args__ = (
        UniqueConstraint("statement_id", name="uq_period_statement_statement"),
    )
    monthly_period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("monthly_periods.id", ondelete="CASCADE"), nullable=False, index=True)
    statement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("statements.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    inclusion_status: Mapped[str] = mapped_column(enum_col(PeriodStatementStatus), nullable=False, index=True, default=PeriodStatementStatus.PENDING, server_default=PeriodStatementStatus.PENDING.value)
    received_late: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    included_from_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("report_versions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    excluded_reason: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=False, index=False, default=None)


class PeriodConsolidation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Fotografía inmutable del cálculo mensual estructurado."""
    __tablename__ = "period_consolidations"
    __table_args__ = (
        UniqueConstraint("monthly_period_id", "consolidation_number", name="uq_period_consolidation_number"),
    )
    monthly_period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("monthly_periods.id", ondelete="CASCADE"), nullable=False, index=True)
    consolidation_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(enum_col(ConsolidationStatus), nullable=False, index=True, default=ConsolidationStatus.STARTED, server_default=ConsolidationStatus.STARTED.value)
    trigger_reason: Mapped[str] = mapped_column(enum_col(ConsolidationTrigger), nullable=False, index=False)
    ruleset_version: Mapped[str] = mapped_column(String(40), nullable=False, unique=False, index=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    statement_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    movement_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    included_spending_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"), server_default=text("0"))
    pending_transfer_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"), server_default=text("0"))
    uncategorized_spending_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"), server_default=text("0"))
    excluded_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"), server_default=text("0"))
    refund_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"), server_default=text("0"))
    fee_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"), server_default=text("0"))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, unique=False, index=False, default='CLP')
    completeness_status: Mapped[str] = mapped_column(enum_col(CompletenessStatus), nullable=False, index=False)
    validation_status: Mapped[str] = mapped_column(enum_col(ConsolidationValidationStatus), nullable=False, index=False)


class Report(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Informe lógico único del período."""
    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("monthly_period_id", name="uq_report_period"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    monthly_period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("monthly_periods.id", ondelete="CASCADE"), nullable=False, index=True)
    current_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("report_versions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    status: Mapped[str] = mapped_column(enum_col(ReportStatus), nullable=False, index=True, default=ReportStatus.DRAFT, server_default=ReportStatus.DRAFT.value)
    completeness_status: Mapped[str] = mapped_column(enum_col(CompletenessStatus), nullable=False, index=False)
    payment_status: Mapped[str] = mapped_column(enum_col(SummaryPaymentStatus), nullable=False, index=False, default=SummaryPaymentStatus.NOT_REQUIRED, server_default=SummaryPaymentStatus.NOT_REQUIRED.value)
    delivery_status: Mapped[str] = mapped_column(enum_col(SummaryDeliveryStatus), nullable=False, index=False, default=SummaryDeliveryStatus.NOT_STARTED, server_default=SummaryDeliveryStatus.NOT_STARTED.value)
    first_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    first_delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class ReportVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Versión inmutable de un informe generada desde una consolidación."""
    __tablename__ = "report_versions"
    __table_args__ = (
        UniqueConstraint("report_id", "version_number", name="uq_report_version_number"),
        Index("uq_report_one_current_version", "report_id", unique=True, postgresql_where=text("status = 'CURRENT'")),
    )
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    period_consolidation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("period_consolidations.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(enum_col(ReportVersionStatus), nullable=False, index=True, default=ReportVersionStatus.GENERATING, server_default=ReportVersionStatus.GENERATING.value)
    generation_reason: Mapped[str] = mapped_column(enum_col(ReportGenerationReason), nullable=False, index=False)
    completeness_status: Mapped[str] = mapped_column(enum_col(CompletenessStatus), nullable=False, index=False)
    identified_spending_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"), server_default=text("0"))
    pending_transfer_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"), server_default=text("0"))
    movement_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    statement_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    primary_category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    html_content_reference: Mapped[str | None] = mapped_column(String(512), nullable=True, unique=False, index=False, default=None)
    pdf_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True, unique=False, index=False, default=None)
    pdf_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=False, default=None)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class ReportStatementReference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Cartolas exactas utilizadas en una versión."""
    __tablename__ = "report_statement_references"
    __table_args__ = (
        UniqueConstraint("report_version_id", "statement_id", name="uq_report_statement_reference"),
    )
    report_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("report_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    statement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("statements.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    included_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    inclusion_reason: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=False)


class ReportMovementReference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Fotografía mínima del movimiento y clasificación usados en la versión."""
    __tablename__ = "report_movement_references"
    __table_args__ = (
        UniqueConstraint("report_version_id", "movement_id", name="uq_report_movement_reference"),
    )
    report_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("report_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    movement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("movements.id", ondelete="CASCADE"), nullable=False, index=True)
    classification_history_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("movement_classification_history.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    spending_treatment: Mapped[str] = mapped_column(enum_col(SpendingTreatment), nullable=False, index=False)
    amount_effect: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    reference_code: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=False, index=True, default=None)


class ReportInsight(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Hallazgo determinístico y explicable del informe."""
    __tablename__ = "report_insights"
    report_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("report_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    insight_type: Mapped[str] = mapped_column(enum_col(InsightType), nullable=False, index=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False, unique=False, index=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_data: Mapped[dict[str, Any] | list[Any]] = mapped_column(JSONType, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class ReportGenerationAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Intento técnico atómico de generar HTML y PDF."""
    __tablename__ = "report_generation_attempts"
    __table_args__ = (
        UniqueConstraint("report_id", "attempt_number", name="uq_report_generation_attempt_number"),
    )
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    report_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("report_versions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    period_consolidation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("period_consolidations.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    task_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=False, default=None)
    status: Mapped[str] = mapped_column(enum_col(ReportAttemptStatus), nullable=False, index=True, default=ReportAttemptStatus.STARTED, server_default=ReportAttemptStatus.STARTED.value)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    html_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    pdf_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    retryable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())


class BillingPlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Plan comercial y precio por informe entregado."""
    __tablename__ = "billing_plans"
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(PlanStatus), nullable=False, index=True, default=PlanStatus.ACTIVE, server_default=PlanStatus.ACTIVE.value)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, unique=False, index=False, default='CLP')
    price_per_delivered_report: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    maximum_accounts: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class Subscription(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Relación comercial sin cobro fijo anticipado."""
    __tablename__ = "subscriptions"
    __table_args__ = (
        Index("uq_subscription_active_user", "user_id", unique=True, postgresql_where=text("status NOT IN ('ENDED')")),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    billing_plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("billing_plans.id", ondelete="RESTRICT"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(enum_col(SubscriptionStatus), nullable=False, index=True, default=SubscriptionStatus.PENDING_PAYMENT_METHOD, server_default=SubscriptionStatus.PENDING_PAYMENT_METHOD.value)
    provider_customer_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=True, default=None)
    default_payment_method_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payment_method_references.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payment_action_required_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class SubscriptionStatusHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Historial de cambios de la suscripción."""
    __tablename__ = "subscription_status_history"
    subscription_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_status: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=False, default=None)
    new_status: Mapped[str] = mapped_column(String(64), nullable=False, unique=False, index=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=False)
    actor_type: Mapped[str] = mapped_column(enum_col(ActorType), nullable=False, index=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=False, default=None)


class PaymentMethodReference(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Referencia tokenizada; no contiene número completo ni CVV."""
    __tablename__ = "payment_method_references"
    __table_args__ = (
        Index("uq_payment_method_one_default", "subscription_id", unique=True, postgresql_where=text("is_default = true AND status = 'ACTIVE'")),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subscription_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    provider_payment_method_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    payment_method_type: Mapped[str] = mapped_column(enum_col(PaymentMethodType), nullable=False, index=False)
    brand: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    last_four_digits: Mapped[str | None] = mapped_column(String(4), nullable=True, unique=False, index=False, default=None)
    expiration_month: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=None)
    expiration_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=None)
    status: Mapped[str] = mapped_column(enum_col(PaymentMethodStatus), nullable=False, index=True, default=PaymentMethodStatus.PENDING_VERIFICATION, server_default=PaymentMethodStatus.PENDING_VERIFICATION.value)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_successful_use_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class PeriodCharge(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Obligación comercial única del período."""
    __tablename__ = "period_charges"
    __table_args__ = (
        UniqueConstraint("monthly_period_id", name="uq_period_charge_period"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    monthly_period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("monthly_periods.id", ondelete="CASCADE"), nullable=False, index=True)
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    billing_plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("billing_plans.id", ondelete="RESTRICT"), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, unique=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(PeriodChargeStatus), nullable=False, index=True, default=PeriodChargeStatus.PENDING, server_default=PeriodChargeStatus.PENDING.value)
    report_completeness: Mapped[str] = mapped_column(enum_col(CompletenessStatus), nullable=False, index=False)
    price_snapshot: Mapped[dict[str, Any] | list[Any]] = mapped_column(JSONType, nullable=False)
    authorized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    charged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class ChargeAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Intento idempotente con el proveedor de pagos."""
    __tablename__ = "charge_attempts"
    __table_args__ = (
        UniqueConstraint("period_charge_id", "attempt_number", "operation_type", name="uq_charge_attempt_number"),
    )
    period_charge_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("period_charges.id", ondelete="CASCADE"), nullable=False, index=True)
    payment_method_reference_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("payment_method_references.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    operation_type: Mapped[str] = mapped_column(enum_col(ChargeOperationType), nullable=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(ChargeAttemptStatus), nullable=False, index=True, default=ChargeAttemptStatus.STARTED, server_default=ChargeAttemptStatus.STARTED.value)
    provider: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    provider_transaction_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=True, default=None)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, unique=False, index=False)
    failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)
    failure_category: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    retry_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class ReportDelivery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Proceso comercial de publicación web y envío por correo."""
    __tablename__ = "report_deliveries"
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    report_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("report_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    period_charge_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("period_charges.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    delivery_type: Mapped[str] = mapped_column(enum_col(DeliveryType), nullable=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(ReportDeliveryStatus), nullable=False, index=True, default=ReportDeliveryStatus.PENDING, server_default=ReportDeliveryStatus.PENDING.value)
    primary_email_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_emails.id", ondelete="CASCADE"), nullable=False, index=True)
    web_publication_status: Mapped[str] = mapped_column(enum_col(WebPublicationStatus), nullable=False, index=False, default=WebPublicationStatus.NOT_STARTED, server_default=WebPublicationStatus.NOT_STARTED.value)
    email_delivery_status: Mapped[str] = mapped_column(enum_col(EmailDeliveryStatus), nullable=False, index=False, default=EmailDeliveryStatus.NOT_STARTED, server_default=EmailDeliveryStatus.NOT_STARTED.value)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    web_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    email_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class DeliveryAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Intento técnico de entrega por canal."""
    __tablename__ = "delivery_attempts"
    __table_args__ = (
        UniqueConstraint("report_delivery_id", "channel", "attempt_number", name="uq_delivery_attempt_number"),
    )
    report_delivery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("report_deliveries.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(enum_col(DeliveryChannel), nullable=False, index=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(enum_col(DeliveryAttemptStatus), nullable=False, index=True, default=DeliveryAttemptStatus.STARTED, server_default=DeliveryAttemptStatus.STARTED.value)
    provider: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=True, default=None)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)
    retryable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())


class Refund(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Anulación económica cuando el servicio no pudo entregarse o hubo duplicidad."""
    __tablename__ = "refunds"
    period_charge_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("period_charges.id", ondelete="CASCADE"), nullable=False, index=True)
    charge_attempt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("charge_attempts.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, unique=False, index=False)
    reason: Mapped[str] = mapped_column(enum_col(RefundReason), nullable=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(RefundStatus), nullable=False, index=True, default=RefundStatus.PENDING, server_default=RefundStatus.PENDING.value)
    provider_refund_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=True, default=None)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)


class BillingEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Webhook idempotente del proveedor de pagos."""
    __tablename__ = "billing_events"
    __table_args__ = (
        UniqueConstraint("provider", "provider_event_id", name="uq_billing_event_provider_event"),
    )
    provider: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    provider_event_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=False, index=False)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=False)
    related_charge_attempt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("charge_attempts.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    related_refund_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("refunds.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    status: Mapped[str] = mapped_column(enum_col(BillingEventStatus), nullable=False, index=True, default=BillingEventStatus.RECEIVED, server_default=BillingEventStatus.RECEIVED.value)
    safe_payload_reference: Mapped[str | None] = mapped_column(String(512), nullable=True, unique=False, index=False, default=None)


class PendingAction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Decisión persistente solicitada al usuario."""
    __tablename__ = "pending_actions"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(enum_col(PendingActionType), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(enum_col(Priority), nullable=False, index=True)
    status: Mapped[str] = mapped_column(enum_col(PendingActionStatus), nullable=False, index=True, default=PendingActionStatus.PENDING, server_default=PendingActionStatus.PENDING.value)
    title: Mapped[str] = mapped_column(String(180), nullable=False, unique=False, index=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    blocking_scope: Mapped[str] = mapped_column(enum_col(BlockingScope), nullable=False, index=False)
    related_entity_type: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    related_entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    monthly_period_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("monthly_periods.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    statement_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("statements.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    movement_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("movements.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    bank_account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    report_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), nullable=True, index=True, default=None)
    available_options: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(JSONType, nullable=True, default=None)
    default_behavior: Mapped[str] = mapped_column(String(180), nullable=False, unique=False, index=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    discarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class ActionResponse(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Respuesta idempotente a una acción pendiente."""
    __tablename__ = "action_responses"
    pending_action_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pending_actions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(enum_col(ActionChannel), nullable=False, index=False)
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    inbound_email_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("inbound_emails.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    response_type: Mapped[str] = mapped_column(String(100), nullable=False, unique=False, index=False)
    structured_value: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(JSONType, nullable=True, default=None)
    remember_decision: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    status: Mapped[str] = mapped_column(enum_col(ActionResponseStatus), nullable=False, index=True, default=ActionResponseStatus.RECEIVED, server_default=ActionResponseStatus.RECEIVED.value)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Comunicación lógica separada de sus intentos de envío."""
    __tablename__ = "notifications"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    notification_type: Mapped[str] = mapped_column(String(100), nullable=False, unique=False, index=True)
    priority: Mapped[str] = mapped_column(enum_col(Priority), nullable=False, index=False)
    recipient_user_email_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_emails.id", ondelete="CASCADE"), nullable=False, index=True)
    related_entity_type: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True, default=None)
    template_version: Mapped[str] = mapped_column(String(40), nullable=False, unique=False, index=False)
    subject_data: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(JSONType, nullable=True, default=None)
    content_data: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(JSONType, nullable=True, default=None)
    status: Mapped[str] = mapped_column(enum_col(NotificationStatus), nullable=False, index=True, default=NotificationStatus.PENDING, server_default=NotificationStatus.PENDING.value)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class NotificationAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Intento técnico idempotente de envío de correo."""
    __tablename__ = "notification_attempts"
    __table_args__ = (
        UniqueConstraint("notification_id", "attempt_number", name="uq_notification_attempt_number"),
    )
    notification_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=True, default=None)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    status: Mapped[str] = mapped_column(enum_col(NotificationAttemptStatus), nullable=False, index=True, default=NotificationAttemptStatus.STARTED, server_default=NotificationAttemptStatus.STARTED.value)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    failure_type: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)
    failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)
    retryable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    retry_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class AuditEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Auditoría mínima sin secretos ni copias completas de datos financieros."""
    __tablename__ = "audit_events"
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    actor_type: Mapped[str] = mapped_column(enum_col(ActorType), nullable=False, index=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=False, default=None)
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True, index=True, default=None)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True, default=None)
    result: Mapped[str] = mapped_column(enum_col(AuditResult), nullable=False, index=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=False, default=None)
    metadata_safe: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(JSONType, nullable=True, default=None)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ConsentRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Aceptación y revocación de términos, privacidad y permisos específicos."""
    __tablename__ = "consent_records"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_type: Mapped[str] = mapped_column(enum_col(ConsentType), nullable=False, index=False)
    document_version: Mapped[str] = mapped_column(String(40), nullable=False, unique=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(ConsentStatus), nullable=False, index=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    source: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=False, default=None)


class SupportAccessGrant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Autorización temporal y limitada para soporte."""
    __tablename__ = "support_access_grants"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    support_case_reference: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=True)
    scope: Mapped[str] = mapped_column(enum_col(SupportScope), nullable=False, index=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(enum_col(SupportGrantStatus), nullable=False, index=True, default=SupportGrantStatus.PENDING, server_default=SupportGrantStatus.PENDING.value)
    authorized_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    authorized_by_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())


class SupportAccessEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Cada consulta o acción de soporte bajo una autorización."""
    __tablename__ = "support_access_events"
    support_access_grant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("support_access_grants.id", ondelete="CASCADE"), nullable=False, index=True)
    support_actor_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=False)
    action: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=False)
    result: Mapped[str] = mapped_column(enum_col(AuditResult), nullable=False, index=False)


class DataRetentionPolicy(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Política versionada de conservación y eliminación."""
    __tablename__ = "data_retention_policies"
    data_type: Mapped[str] = mapped_column(String(100), nullable=False, unique=False, index=True)
    retention_duration: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    retention_trigger: Mapped[str] = mapped_column(String(100), nullable=False, unique=False, index=False)
    deletion_method: Mapped[str] = mapped_column(String(100), nullable=False, unique=False, index=False)
    legal_hold_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    status: Mapped[str] = mapped_column(enum_col(RetentionPolicyStatus), nullable=False, index=True, default=RetentionPolicyStatus.ACTIVE, server_default=RetentionPolicyStatus.ACTIVE.value)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class DataRetentionJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Trabajo verificable generado por una política de conservación."""
    __tablename__ = "data_retention_jobs"
    retention_policy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_retention_policies.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(enum_col(DeletionJobStatus), nullable=False, index=True, default=DeletionJobStatus.SCHEDULED, server_default=DeletionJobStatus.SCHEDULED.value)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    last_error_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)


class DataExportRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Exportación temporal y protegida de datos del usuario."""
    __tablename__ = "data_export_requests"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scope: Mapped[str] = mapped_column(enum_col(ExportScope), nullable=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(ExportStatus), nullable=False, index=True, default=ExportStatus.REQUESTED, server_default=ExportStatus.REQUESTED.value)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sensitive_verification_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    download_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    file_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True, unique=False, index=False, default=None)
    file_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=False, index=False, default=None)
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)


class DeletionRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Solicitud compuesta de eliminación individual, histórica o completa."""
    __tablename__ = "deletion_requests"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    deletion_type: Mapped[str] = mapped_column(enum_col(DeletionType), nullable=False, index=False)
    target_entity_type: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    target_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True, default=None)
    status: Mapped[str] = mapped_column(enum_col(DeletionStatus), nullable=False, index=True, default=DeletionStatus.REQUESTED, server_default=DeletionStatus.REQUESTED.value)
    requested_by: Mapped[str] = mapped_column(enum_col(ActorType), nullable=False, index=False)
    sensitive_verification_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)


class DeletionStep(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Paso idempotente de una eliminación compuesta."""
    __tablename__ = "deletion_steps"
    __table_args__ = (
        UniqueConstraint("deletion_request_id", "execution_order", name="uq_deletion_step_order"),
    )
    deletion_request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deletion_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    step_type: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=False)
    entity_type: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=False, index=False, default=None)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=False, default=None)
    execution_order: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(enum_col(DeletionStatus), nullable=False, index=True, default=DeletionStatus.SCHEDULED, server_default=DeletionStatus.SCHEDULED.value)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)


class PrivacyRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Solicitud formal de acceso, rectificación, restricción, oposición o portabilidad."""
    __tablename__ = "privacy_requests"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    request_type: Mapped[str] = mapped_column(enum_col(PrivacyRequestType), nullable=False, index=False)
    status: Mapped[str] = mapped_column(enum_col(PrivacyRequestStatus), nullable=False, index=True, default=PrivacyRequestStatus.REQUESTED, server_default=PrivacyRequestStatus.REQUESTED.value)
    description: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    resolution_summary: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)


class OutboxEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Evento transaccional durable antes de publicarlo a Celery."""
    __tablename__ = "outbox_events"
    __table_args__ = (
        Index("ix_outbox_dispatch", "status", "available_at"),
    )
    event_type: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=True)
    aggregate_type: Mapped[str] = mapped_column(String(80), nullable=False, unique=False, index=True)
    aggregate_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    payload_safe: Mapped[dict[str, Any] | list[Any]] = mapped_column(JSONType, nullable=False)
    status: Mapped[str] = mapped_column(enum_col(OutboxStatus), nullable=False, index=True, default=OutboxStatus.PENDING, server_default=OutboxStatus.PENDING.value)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    last_error_code: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=False, index=False, default=None)


class SystemJobExecution(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Ejecución registrada de trabajos programados y mantenimiento."""
    __tablename__ = "system_job_executions"
    job_type: Mapped[str] = mapped_column(String(120), nullable=False, unique=False, index=True)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    status: Mapped[str] = mapped_column(enum_col(SystemJobStatus), nullable=False, index=True, default=SystemJobStatus.SCHEDULED, server_default=SystemJobStatus.SCHEDULED.value)
    task_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=False, index=True, default=None)
    processed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    success_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    error_summary_safe: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
