"""Phase 3.6 audit regressions for boundaries and the disposable database."""

import asyncio
import os

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.contracts.body_limit import ProfileBodyLimit
from app.contracts.errors import ErrorEnvelope
from app.db.session import owned_transaction
from app.main import app
from app.modules.auth.verification import authenticated_user
from scripts.audit_secrets import scan
from scripts.seed_dev import ANIME, A


def test_bootstrap_declared_body_limit():
    request_id = "00000000-0000-0000-0000-000000000099"
    with TestClient(app) as client:
        response = client.post(
            "/v1/me/bootstrap",
            content=b"x" * 16385,
            headers={"X-Request-ID": request_id, "Content-Type": "application/json"},
        )
    assert response.status_code == 413
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-request-id"] == request_id
    assert ErrorEnvelope.model_validate(response.json()).error.code == "PAYLOAD_TOO_LARGE"


async def test_bootstrap_chunked_limit_and_total_deadline():
    async def chunks():
        yield b"12345"
        yield b"67890"

    async def stalled():
        await asyncio.sleep(0.08)
        yield b"{}"

    wrapped = ProfileBodyLimit(app, max_bytes=6, read_timeout=0.02)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=wrapped), base_url="http://test"
    ) as client:
        response = await client.post("/v1/me/bootstrap", content=chunks())
        assert response.status_code == 413
        response = await client.post("/v1/me/bootstrap", content=stalled())
        assert response.status_code == 408
        assert ErrorEnvelope.model_validate(response.json()).error.code == "REQUEST_TIMEOUT"


def test_unexpected_error_does_not_log_private_values(caplog):
    marker = "SYNTHETIC_PRIVATE_TEST_VALUE"

    async def broken():
        raise RuntimeError(marker)

    app.dependency_overrides[authenticated_user] = broken
    try:
        with TestClient(app) as client:
            response = client.get("/v1/me")
            assert response.status_code == 500
            assert ErrorEnvelope.model_validate(response.json()).error.code == "INTERNAL_ERROR"
            assert marker not in response.text
            assert marker not in caplog.text
            assert response.headers["x-request-id"] in caplog.text
    finally:
        app.dependency_overrides.pop(authenticated_user, None)


def test_settings_repr_and_secret_scan():
    fake = "synthetic-database-password"
    settings = Settings(
        _env_file=None, database_url=f"postgresql+psycopg://ani_app:{fake}@localhost/db"
    )
    assert fake not in repr(settings)
    assert "database credential" in scan("source.py", settings.database_url.encode())
    assert "sensitive file type" in scan(".env.local", b"")
    dummy_token = b"ghp_" + b"a" * 40
    assert scan("source.py", dummy_token) == {"GitHub token"}
    assert (
        scan(
            ".env.example",
            b"DATABASE_URL=postgresql+psycopg://ani_app:local_app_password@localhost/db",
        )
        == set()
    )


@pytest.mark.postgres
async def test_rollback_restores_owned_state_and_pool_scope():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL unavailable")
    db = create_async_engine(url, pool_size=1, max_overflow=0)
    try:
        with pytest.raises(RuntimeError, match="synthetic rollback"):
            async with owned_transaction(A, db) as session:
                await session.execute(
                    text("INSERT INTO ani.library_entries(user_id,title_id) VALUES (:u,:t)"),
                    {"u": A, "t": ANIME},
                )
                raise RuntimeError("synthetic rollback")
        async with db.connect() as conn:
            assert await conn.scalar(text("SELECT ani.account_id()")) is None
        async with owned_transaction(A, db) as session:
            assert (
                await session.scalar(
                    text("SELECT count(*) FROM ani.library_entries WHERE title_id=:t"), {"t": ANIME}
                )
                == 0
            )
    finally:
        await db.dispose()


@pytest.mark.postgres
async def test_readiness_requires_restricted_runtime_role(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    admin = os.getenv("TEST_ADMIN_DATABASE_URL")
    if not url or not admin:
        pytest.skip("Disposable runtime and administrator database URLs required")
    runtime = create_async_engine(url)
    privileged = create_async_engine(admin)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            monkeypatch.setattr("app.main.engine", lambda: runtime)
            assert (await client.get("/health/ready")).json() == {"status": "ready"}
            monkeypatch.setattr("app.main.engine", lambda: privileged)
            response = await client.get("/health/ready")
            assert response.status_code == 503
            assert response.json() == {"status": "not_ready"}
    finally:
        await runtime.dispose()
        await privileged.dispose()
