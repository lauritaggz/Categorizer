from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from cashando.config import get_settings
from services.api.app.http_errors import SafeServiceUnavailableError
from services.api.app.routers.auth import router as auth_router
from services.api.app.schemas.auth import UNAVAILABLE_BODY

settings = get_settings()
app = FastAPI(title="CashAndo API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)


@app.exception_handler(SafeServiceUnavailableError)
async def safe_service_unavailable_handler(
    _request: Request,
    _exc: SafeServiceUnavailableError,
) -> JSONResponse:
    return JSONResponse(status_code=503, content=UNAVAILABLE_BODY.model_dump())


@app.get("/api/v1/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "api", "version": "0.1.0"}
