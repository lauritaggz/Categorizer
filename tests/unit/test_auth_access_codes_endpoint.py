"""Unit tests for access-code HTTP endpoint mapping (Historia 1.1D)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.requests import Request

from cashando.auth.decision import AccessCodeRequestDecision, AccessCodeRequestDecisionCode
from cashando.auth.email_normalize import normalize_email_address
from cashando.auth.persist_result import PersistAccessCodeResult, PersistAccessCodeResultCode
from cashando.infrastructure.ip import InvalidClientIpError
from services.api.app.client_ip import MissingClientIpError, resolve_request_client_ip
from services.api.app.deps import get_canonical_client_ip, get_decision_service, get_persist_service
from services.api.app.main import app
from services.api.app.schemas.auth import (
    ACCEPTED_BODY,
    AccessCodeRequest,
)
from cashando.db.session import get_session


NEUTRAL = ACCEPTED_BODY.model_dump()
PATH = "/api/v1/auth/access-codes"


@dataclass
class FakeDecisionService:
    decision: AccessCodeRequestDecision
    calls: list[dict[str, str]] = field(default_factory=list)

    async def analyze(self, *, normalized_email: str, client_ip: str) -> AccessCodeRequestDecision:
        self.calls.append({"normalized_email": normalized_email, "client_ip": client_ip})
        return self.decision


@dataclass
class FakePersistService:
    result: PersistAccessCodeResult
    calls: list[Any] = field(default_factory=list)

    async def execute(self, **kwargs: Any) -> PersistAccessCodeResult:
        self.calls.append(kwargs)
        return self.result


@dataclass
class FakeSession:
    commits: int = 0

    async def commit(self) -> None:
        self.commits += 1


def _client(
    *,
    decision: AccessCodeRequestDecision,
    persist: PersistAccessCodeResult | None = None,
    ip: str = "203.0.113.10",
) -> tuple[TestClient, FakeDecisionService, FakePersistService, FakeSession]:
    decision_svc = FakeDecisionService(decision)
    persist_svc = FakePersistService(
        persist
        or PersistAccessCodeResult(
            code=PersistAccessCodeResultCode.CREATED,
            access_code_id=uuid.uuid4(),
            notification_id=uuid.uuid4(),
            expires_at=datetime(2026, 8, 2, 20, 0, tzinfo=UTC),
        )
    )
    session = FakeSession()

    async def _session():
        yield session

    app.dependency_overrides[get_canonical_client_ip] = lambda: ip
    app.dependency_overrides[get_decision_service] = lambda: decision_svc
    app.dependency_overrides[get_persist_service] = lambda: persist_svc
    app.dependency_overrides[get_session] = _session
    return TestClient(app), decision_svc, persist_svc, session


def _clear_overrides() -> None:
    app.dependency_overrides.clear()


def test_schema_valid_email() -> None:
    model = AccessCodeRequest(email="User@Example.CL")
    # EmailStr normalizes the domain to lowercase; local-part casing may be preserved.
    assert str(model.email).lower() == "user@example.cl"
    assert "@" in str(model.email)


def test_schema_invalid_email() -> None:
    with pytest.raises(ValidationError):
        AccessCodeRequest(email="not-an-email")


def test_normalization_used_by_endpoint() -> None:
    assert normalize_email_address("User@Example.CL") == "user@example.cl"
    client, decision_svc, persist_svc, _ = _client(
        decision=AccessCodeRequestDecision(code=AccessCodeRequestDecisionCode.UNKNOWN_EMAIL)
    )
    try:
        response = client.post(PATH, json={"email": "User@Example.CL"})
        assert response.status_code == 202
        assert decision_svc.calls[0]["normalized_email"] == "user@example.cl"
        assert persist_svc.calls == []
    finally:
        _clear_overrides()


def test_resolve_ip_from_request_client_host() -> None:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "path": "/",
        "raw_path": b"/",
        "headers": [],
        "client": ("198.51.100.20", 44321),
        "server": ("127.0.0.1", 80),
        "scheme": "http",
        "query_string": b"",
    }
    request = Request(scope)
    assert resolve_request_client_ip(request) == "198.51.100.20"


def test_resolve_ip_ignores_forwarded_header() -> None:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "path": "/",
        "raw_path": b"/",
        "headers": [(b"x-forwarded-for", b"8.8.8.8")],
        "client": ("203.0.113.55", 1111),
        "server": ("127.0.0.1", 80),
        "scheme": "http",
        "query_string": b"",
    }
    request = Request(scope)
    assert resolve_request_client_ip(request) == "203.0.113.55"


def test_invalid_ip_raises() -> None:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "path": "/",
        "raw_path": b"/",
        "headers": [],
        "client": ("testclient", 50000),
        "server": ("127.0.0.1", 80),
        "scheme": "http",
        "query_string": b"",
    }
    with pytest.raises(InvalidClientIpError):
        resolve_request_client_ip(Request(scope))


def test_missing_client_raises() -> None:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "path": "/",
        "raw_path": b"/",
        "headers": [],
        "client": None,
        "server": ("127.0.0.1", 80),
        "scheme": "http",
        "query_string": b"",
    }
    with pytest.raises(MissingClientIpError):
        resolve_request_client_ip(Request(scope))


@pytest.mark.parametrize(
    "code",
    [
        AccessCodeRequestDecisionCode.UNKNOWN_EMAIL,
        AccessCodeRequestDecisionCode.INELIGIBLE_ACCOUNT,
        AccessCodeRequestDecisionCode.COOLDOWN_ACTIVE,
        AccessCodeRequestDecisionCode.EMAIL_RATE_LIMITED,
    ],
)
def test_silent_decisions_return_identical_202(code: AccessCodeRequestDecisionCode) -> None:
    client, _, persist_svc, session = _client(
        decision=AccessCodeRequestDecision(code=code, user_id=uuid.uuid4())
    )
    try:
        response = client.post(PATH, json={"email": "a@example.com"})
        assert response.status_code == 202
        assert response.json() == NEUTRAL
        assert persist_svc.calls == []
        assert session.commits == 1
        body = response.json()
        assert "access_code_id" not in body
        assert "otp" not in body
        assert "pepper" not in str(body).lower()
    finally:
        _clear_overrides()


def test_allowed_runs_persist_once_and_returns_202() -> None:
    user_id = uuid.uuid4()
    email_id = uuid.uuid4()
    client, _, persist_svc, session = _client(
        decision=AccessCodeRequestDecision(
            code=AccessCodeRequestDecisionCode.ALLOWED,
            user_id=user_id,
            user_email_id=email_id,
        )
    )
    try:
        response = client.post(PATH, json={"email": "ok@example.com"})
        assert response.status_code == 202
        assert response.json() == NEUTRAL
        assert len(persist_svc.calls) == 1
        assert persist_svc.calls[0]["decision"].user_id == user_id
        # 1.1C owns commit — endpoint must not commit again on ALLOWED.
        assert session.commits == 0
        assert response.json() == NEUTRAL
    finally:
        _clear_overrides()


def test_ip_rate_limited_returns_429_with_retry_after() -> None:
    client, _, persist_svc, session = _client(
        decision=AccessCodeRequestDecision(
            code=AccessCodeRequestDecisionCode.IP_RATE_LIMITED,
            retry_after_seconds=42,
        )
    )
    try:
        response = client.post(PATH, json={"email": "a@example.com"})
        assert response.status_code == 429
        assert response.headers["Retry-After"] == "42"
        assert response.json()["status"] == "rate_limited"
        assert "correo" not in response.json()["message"].lower()
        assert persist_svc.calls == []
        assert session.commits == 1
    finally:
        _clear_overrides()


def test_infrastructure_error_returns_503() -> None:
    client, _, persist_svc, _ = _client(
        decision=AccessCodeRequestDecision(
            code=AccessCodeRequestDecisionCode.INFRASTRUCTURE_ERROR
        )
    )
    try:
        response = client.post(PATH, json={"email": "a@example.com"})
        assert response.status_code == 503
        assert response.json()["status"] == "unavailable"
        assert "redis" not in response.json()["message"].lower()
        assert persist_svc.calls == []
    finally:
        _clear_overrides()


def test_persist_infrastructure_failure_returns_503() -> None:
    client, _, persist_svc, _ = _client(
        decision=AccessCodeRequestDecision(
            code=AccessCodeRequestDecisionCode.ALLOWED,
            user_id=uuid.uuid4(),
            user_email_id=uuid.uuid4(),
        ),
        persist=PersistAccessCodeResult(code=PersistAccessCodeResultCode.REDIS_UNAVAILABLE),
    )
    try:
        response = client.post(PATH, json={"email": "a@example.com"})
        assert response.status_code == 503
        assert len(persist_svc.calls) == 1
    finally:
        _clear_overrides()


def test_invalid_email_returns_422() -> None:
    client, decision_svc, persist_svc, _ = _client(
        decision=AccessCodeRequestDecision(code=AccessCodeRequestDecisionCode.UNKNOWN_EMAIL)
    )
    try:
        response = client.post(PATH, json={"email": "not-valid"})
        assert response.status_code == 422
        assert decision_svc.calls == []
        assert persist_svc.calls == []
    finally:
        _clear_overrides()


def test_anti_enumeration_same_body_across_silent_paths() -> None:
    bodies = []
    for code in (
        AccessCodeRequestDecisionCode.UNKNOWN_EMAIL,
        AccessCodeRequestDecisionCode.INELIGIBLE_ACCOUNT,
        AccessCodeRequestDecisionCode.COOLDOWN_ACTIVE,
        AccessCodeRequestDecisionCode.EMAIL_RATE_LIMITED,
        AccessCodeRequestDecisionCode.ALLOWED,
    ):
        persist = PersistAccessCodeResult(
            code=PersistAccessCodeResultCode.CREATED,
            access_code_id=uuid.uuid4(),
            notification_id=uuid.uuid4(),
        )
        client, _, _, _ = _client(
            decision=AccessCodeRequestDecision(
                code=code,
                user_id=uuid.uuid4() if code != AccessCodeRequestDecisionCode.UNKNOWN_EMAIL else None,
                user_email_id=(
                    uuid.uuid4()
                    if code
                    in {
                        AccessCodeRequestDecisionCode.ALLOWED,
                        AccessCodeRequestDecisionCode.INELIGIBLE_ACCOUNT,
                        AccessCodeRequestDecisionCode.COOLDOWN_ACTIVE,
                    }
                    else None
                ),
            ),
            persist=persist,
        )
        try:
            response = client.post(PATH, json={"email": "x@example.com"})
            assert response.status_code == 202
            bodies.append((response.json(), dict(response.headers)))
        finally:
            _clear_overrides()

    first_json = bodies[0][0]
    for body, _headers in bodies:
        assert body == first_json == NEUTRAL


def test_no_celery_import_in_auth_router() -> None:
    import services.api.app.routers.auth as auth_mod
    from pathlib import Path

    assert not hasattr(auth_mod, "celery")
    source = Path(auth_mod.__file__).read_text(encoding="utf-8")
    assert "celery" not in source.lower()
    assert "NotificationAttempt" not in source
