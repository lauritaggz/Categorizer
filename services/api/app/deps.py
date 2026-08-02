"""FastAPI dependencies for CashAndo API (Historia 1.1D)."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from cashando.auth.cooldown import AccessCodeCooldownRepository
from cashando.auth.eligibility import EligibilityRepository
from cashando.auth.login_attempts import LoginAttemptRecorder
from cashando.auth.otp_ephemeral_store import RedisEphemeralOtpStore
from cashando.auth.persist_access_code_request import PersistAccessCodeRequestService
from cashando.auth.request_decision_service import AccessCodeRequestDecisionService
from cashando.config import Settings, get_settings
from cashando.db.session import get_session
from cashando.infrastructure.clock import SystemClock
from cashando.infrastructure.ip import InvalidClientIpError
from cashando.infrastructure.rate_limit import RedisRateLimiter
from services.api.app.client_ip import MissingClientIpError, resolve_request_client_ip
from services.api.app.http_errors import SafeServiceUnavailableError

logger = logging.getLogger(__name__)


def get_app_settings() -> Settings:
    return get_settings()


async def get_redis() -> AsyncIterator[Redis]:
    settings = get_app_settings()
    client = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()


async def get_canonical_client_ip(request: Request) -> str:
    """Dependency: canonical peer IP. Does not read proxy headers."""
    try:
        return resolve_request_client_ip(request)
    except (MissingClientIpError, InvalidClientIpError):
        logger.warning("auth_client_ip_unresolved")
        raise SafeServiceUnavailableError from None


def get_decision_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> AccessCodeRequestDecisionService:
    clock = SystemClock()
    return AccessCodeRequestDecisionService(
        settings=settings,
        eligibility=EligibilityRepository(session),
        cooldown=AccessCodeCooldownRepository(
            session, clock, settings.auth_code_resend_seconds
        ),
        rate_limiter=RedisRateLimiter(
            redis,
            email_limit=settings.auth_email_rate_limit_per_hour,
            ip_limit=settings.auth_ip_rate_limit_per_hour,
            session=session,
            clock=clock,
        ),
        login_attempts=LoginAttemptRecorder(session, clock),
        clock=clock,
    )


def get_persist_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> PersistAccessCodeRequestService:
    return PersistAccessCodeRequestService(
        session=session,
        settings=settings,
        otp_store=RedisEphemeralOtpStore(redis),
        clock=SystemClock(),
    )


SessionDep = Annotated[AsyncSession, Depends(get_session)]
DecisionServiceDep = Annotated[
    AccessCodeRequestDecisionService, Depends(get_decision_service)
]
PersistServiceDep = Annotated[
    PersistAccessCodeRequestService, Depends(get_persist_service)
]
ClientIpDep = Annotated[str, Depends(get_canonical_client_ip)]

__all__ = [
    "ClientIpDep",
    "DecisionServiceDep",
    "InvalidClientIpError",
    "MissingClientIpError",
    "PersistServiceDep",
    "SessionDep",
    "get_app_settings",
    "get_canonical_client_ip",
    "get_decision_service",
    "get_persist_service",
    "get_redis",
    "get_session",
]
