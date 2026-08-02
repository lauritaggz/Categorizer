"""Auth HTTP routes — request LOGIN access code (Historia 1.1D)."""

from __future__ import annotations

import hashlib
import logging
import time
import uuid

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from cashando.auth.decision import AccessCodeRequestDecisionCode
from cashando.auth.email_normalize import normalize_email_address
from cashando.auth.persist_result import PersistAccessCodeResultCode
from services.api.app.deps import (
    ClientIpDep,
    DecisionServiceDep,
    PersistServiceDep,
    SessionDep,
)
from services.api.app.schemas.auth import (
    ACCEPTED_BODY,
    RATE_LIMITED_BODY,
    UNAVAILABLE_BODY,
    AccessCodeAcceptedResponse,
    AccessCodeRateLimitedResponse,
    AccessCodeRequest,
    AccessCodeUnavailableResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

_SILENT_DECISION_CODES = frozenset(
    {
        AccessCodeRequestDecisionCode.UNKNOWN_EMAIL,
        AccessCodeRequestDecisionCode.INELIGIBLE_ACCOUNT,
        AccessCodeRequestDecisionCode.COOLDOWN_ACTIVE,
        AccessCodeRequestDecisionCode.EMAIL_RATE_LIMITED,
    }
)

_PERSIST_INFRA_CODES = frozenset(
    {
        PersistAccessCodeResultCode.REDIS_UNAVAILABLE,
        PersistAccessCodeResultCode.REDIS_KEY_EXISTS,
        PersistAccessCodeResultCode.INFRASTRUCTURE_ERROR,
        PersistAccessCodeResultCode.CONCURRENCY_CONFLICT,
        PersistAccessCodeResultCode.REJECTED_NOT_ALLOWED,
        PersistAccessCodeResultCode.REJECTED_MISSING_IDS,
        PersistAccessCodeResultCode.REJECTED_INVALID_PURPOSE,
    }
)


def _email_digest(normalized_email: str) -> str:
    return hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()[:12]


def _accepted_response() -> JSONResponse:
    return JSONResponse(
        status_code=202,
        content=ACCEPTED_BODY.model_dump(),
    )


def _unavailable_response() -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content=UNAVAILABLE_BODY.model_dump(),
    )


@router.post(
    "/access-codes",
    response_model=AccessCodeAcceptedResponse,
    status_code=202,
    summary="Solicitar código de acceso temporal",
    responses={
        202: {
            "model": AccessCodeAcceptedResponse,
            "description": "Solicitud aceptada (respuesta neutral; no confirma elegibilidad).",
        },
        422: {"description": "Correo inválido (validación Pydantic/EmailStr)."},
        429: {
            "model": AccessCodeRateLimitedResponse,
            "description": "Abuso global por IP.",
            "headers": {
                "Retry-After": {
                    "description": "Segundos hasta poder reintentar.",
                    "schema": {"type": "integer"},
                }
            },
        },
        503: {
            "model": AccessCodeUnavailableResponse,
            "description": "Dependencia no disponible.",
        },
    },
)
async def request_access_code(
    payload: AccessCodeRequest,
    session: SessionDep,
    decision_service: DecisionServiceDep,
    persist_service: PersistServiceDep,
    client_ip: ClientIpDep,
) -> JSONResponse:
    """Coordinate 1.1B decision + optional 1.1C persistence. Never sends email."""
    started = time.perf_counter()
    request_id = str(uuid.uuid4())
    normalized_email = normalize_email_address(str(payload.email))
    email_tag = _email_digest(normalized_email)

    try:
        decision = await decision_service.analyze(
            normalized_email=normalized_email,
            client_ip=client_ip,
        )
    except Exception:
        logger.exception(
            "auth_access_code_decision_unexpected",
            extra={"request_id": request_id, "email_digest": email_tag},
        )
        return _unavailable_response()

    duration_ms = int((time.perf_counter() - started) * 1000)
    logger.info(
        "auth_access_code_decision",
        extra={
            "request_id": request_id,
            "email_digest": email_tag,
            "decision": decision.code.value,
            "duration_ms": duration_ms,
        },
    )

    if decision.code is AccessCodeRequestDecisionCode.IP_RATE_LIMITED:
        await session.commit()
        retry_after = max(1, int(decision.retry_after_seconds or 3600))
        return JSONResponse(
            status_code=429,
            content=RATE_LIMITED_BODY.model_dump(),
            headers={"Retry-After": str(retry_after)},
        )

    if decision.code in _SILENT_DECISION_CODES:
        await session.commit()
        return _accepted_response()

    if decision.code is AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR:
        await session.commit()
        return _unavailable_response()

    if decision.code is not AccessCodeRequestDecisionCode.ALLOWED:
        logger.warning(
            "auth_access_code_unmapped_decision",
            extra={"request_id": request_id, "decision": decision.code.value},
        )
        await session.commit()
        return _unavailable_response()

    # ALLOWED → persist (1.1C owns commit/rollback). Do not commit again here.
    try:
        persist_result = await persist_service.execute(
            decision=decision,
            canonical_ip=client_ip,
        )
    except Exception:
        logger.exception(
            "auth_access_code_persist_unexpected",
            extra={"request_id": request_id, "email_digest": email_tag},
        )
        return _unavailable_response()

    logger.info(
        "auth_access_code_persist",
        extra={
            "request_id": request_id,
            "email_digest": email_tag,
            "persist": persist_result.code.value,
            "duration_ms": int((time.perf_counter() - started) * 1000),
        },
    )

    if persist_result.code is PersistAccessCodeResultCode.CREATED:
        return _accepted_response()

    if persist_result.code in _PERSIST_INFRA_CODES:
        return _unavailable_response()

    return _unavailable_response()
