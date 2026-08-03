from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CASHANDO_", env_file=".env", extra="ignore")

    env: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    database_url: str = "postgresql+psycopg://cashando:cashando@localhost:5432/cashando"
    redis_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    temp_storage_path: Path = Path("/data/temporary")
    secret_key: str = "development-only"
    frontend_origin: str = "http://localhost:5173"

    # OTP / auth request (Historia 1.1A). Pepper is required and separate from secret_key.
    otp_pepper: SecretStr
    otp_pepper_version: str = "1"
    auth_otp_ttl_seconds: int = 600
    auth_code_resend_seconds: int = 60
    auth_email_rate_limit_per_hour: int = 10
    auth_ip_rate_limit_per_hour: int = 30

    # Notifications / outbox (Historia 1.1E)
    notification_provider: str = "development"
    dev_mailbox_path: Path = Path("storage/temporary/dev-mailbox")
    outbox_batch_size: int = 50
    outbox_dispatch_interval_seconds: int = 5
    notification_retry_base_seconds: int = 5
    notification_max_attempts: int = 3

    @field_validator("otp_pepper")
    @classmethod
    def otp_pepper_must_not_be_empty(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("otp_pepper must not be empty")
        return value

    @field_validator("otp_pepper_version")
    @classmethod
    def otp_pepper_version_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("otp_pepper_version must not be empty")
        return value

    @field_validator(
        "auth_otp_ttl_seconds",
        "auth_code_resend_seconds",
        "auth_email_rate_limit_per_hour",
        "auth_ip_rate_limit_per_hour",
        "outbox_batch_size",
        "outbox_dispatch_interval_seconds",
        "notification_retry_base_seconds",
        "notification_max_attempts",
    )
    @classmethod
    def positive_auth_limits(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("auth numeric settings must be positive integers")
        return value

    @model_validator(mode="after")
    def pepper_distinct_from_secret_key(self) -> Settings:
        # Soft check: warn via validation only when equal and clearly insecure reuse.
        if self.otp_pepper.get_secret_value() == self.secret_key:
            raise ValueError("otp_pepper must be distinct from secret_key")
        return self

    def __repr__(self) -> str:
        return (
            f"Settings(env={self.env!r}, log_level={self.log_level!r}, "
            f"otp_pepper=SecretStr('**********'), "
            f"otp_pepper_version={self.otp_pepper_version!r}, "
            f"auth_otp_ttl_seconds={self.auth_otp_ttl_seconds}, "
            f"auth_code_resend_seconds={self.auth_code_resend_seconds}, "
            f"auth_email_rate_limit_per_hour={self.auth_email_rate_limit_per_hour}, "
            f"auth_ip_rate_limit_per_hour={self.auth_ip_rate_limit_per_hour})"
        )

    def model_dump(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        data = super().model_dump(*args, **kwargs)
        if "otp_pepper" in data:
            data["otp_pepper"] = "**********"
        return data


@lru_cache
def get_settings() -> Settings:
    return Settings()
