"""HTTP schemas for access-code request (Historia 1.1D)."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class AccessCodeRequest(BaseModel):
    email: EmailStr = Field(..., description="Correo del solicitante (se normaliza en el servidor).")


class AccessCodeAcceptedResponse(BaseModel):
    status: str = "accepted"
    message: str = (
        "Si el correo corresponde a una cuenta elegible, enviaremos un código temporal."
    )


class AccessCodeRateLimitedResponse(BaseModel):
    status: str = "rate_limited"
    message: str = "Se realizaron demasiadas solicitudes. Intenta nuevamente más tarde."


class AccessCodeUnavailableResponse(BaseModel):
    status: str = "unavailable"
    message: str = (
        "El servicio no está disponible temporalmente. Intenta nuevamente más tarde."
    )


# Canonical bodies — identical across all silent 202 paths (anti-enumeration).
ACCEPTED_BODY = AccessCodeAcceptedResponse()
RATE_LIMITED_BODY = AccessCodeRateLimitedResponse()
UNAVAILABLE_BODY = AccessCodeUnavailableResponse()
