from fastapi import FastAPI, Header, HTTPException, status

app = FastAPI(title="CashAndo Email Ingestion", version="0.1.0")


@app.get("/api/v1/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "email-ingestion", "version": "0.1.0"}


@app.post("/api/v1/webhooks/email", status_code=status.HTTP_202_ACCEPTED)
async def email_webhook(
    payload: dict,
    x_provider_signature: str | None = Header(default=None),
) -> dict[str, str]:
    if not x_provider_signature:
        raise HTTPException(status_code=401, detail="Missing provider signature")
    # Provider signature validation and durable inbound-email creation are pending epics.
    return {"status": "accepted"}
