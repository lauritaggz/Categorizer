from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from cashando.config import get_settings

settings = get_settings()
app = FastAPI(title="CashAndo API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "api", "version": "0.1.0"}
