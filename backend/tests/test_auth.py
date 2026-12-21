"""Isolated issuer tests sign real JWTs; no fixture-auth bypass exists in the API."""

import asyncio
import os
import time
from functools import partial
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from pydantic import ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.db.session import owned_transaction
from app.main import app
from app.modules.auth import profiles, verification
from app.modules.auth.verification import BoundaryError, SupabaseVerifier
from scripts.seed_dev import ENTRY_A, ENTRY_B, MANHWA, PRIVATE_A, PRIVATE_B, A, B

ORIGIN = "http://127.0.0.1:54321"
ISSUER = ORIGIN + "/auth/v1"


def config(**kw):
    values = {
        "app_env": "test",
        "supabase_url": ORIGIN,
        "supabase_jwt_issuer": ISSUER,
        "supabase_jwt_allowed_algs": "ES256",
    }
    return Settings(_env_file=None, **(values | kw))


class Issuer:
    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.kid = "first"
        self.requests = 0

    def jwk(self):
        return jwt.algorithms.ECAlgorithm.to_jwk(self.key.public_key(), as_dict=True) | {
            "kid": self.kid,
            "alg": "ES256",
            "use": "sig",
        }

    def token(self, subject=A, **changes):
        now = int(time.time())
        claims = {
            "iss": ISSUER,
            "aud": "authenticated",
            "iat": now,
            "exp": now + 300,
            "sub": str(subject),
            "role": "authenticated",
            "session_id": str(uuid4()),
            "is_anonymous": False,
        }
        return jwt.encode(claims | changes, self.key, algorithm="ES256", headers={"kid": self.kid})

    def response(self, request):
        self.requests += 1
        assert str(request.url) == ISSUER + "/.well-known/jwks.json"
        assert "authorization" not in request.headers
        return httpx.Response(200, json={"keys": [self.jwk()]})

    def verifier(self):
        return SupabaseVerifier(config(), httpx.MockTransport(self.response))


async def test_verified_jwt_and_key_cache():
    issuer = Issuer()
    verifier = issuer.verifier()
    assert (await verifier.verify(issuer.token())).subject == A
    assert (await verifier.verify(issuer.token(B))).subject == B
    assert issuer.requests == 1


async def test_authentication_independent_of_metadata_provider():
    issuer = Issuer()
    settings = config(
        app_env="local",
        metadata_provider="wikidata",
        metadata_live_enabled=True,
        dev_fixture_mode=False,
    )
    verifier = SupabaseVerifier(settings, httpx.MockTransport(issuer.response))
    assert (await verifier.verify(issuer.token())).subject == A
    assert not settings.mal_api_enabled


async def test_rs256_configured_public_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    public.update(kid="rsa-proof", alg="RS256", key_ops=["verify"])
    claims = jwt.decode(Issuer().token(), options={"verify_signature": False})
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "rsa-proof"})
    verifier = SupabaseVerifier(
        config(supabase_jwt_allowed_algs="RS256"),
        httpx.MockTransport(lambda r: httpx.Response(200, json={"keys": [public]})),
    )
    assert (await verifier.verify(token)).subject == A


@pytest.mark.parametrize(
    "changes",
    [
        {"exp": 1},
        {"iss": "https://wrong.invalid/auth/v1"},
        {"aud": "anon"},
        {"sub": "invalid"},
        {"sub": "00000000-0000-0000-0000-000000000000"},
        {"role": "service_role"},
        {"is_anonymous": True},
        {"session_id": "invalid"},
        {"iat": 9999999999},
        {"nbf": 9999999999},
        {"exp": "9999999999"},
    ],
)
async def test_wrong_claims(changes):
    issuer = Issuer()
    with pytest.raises(BoundaryError) as exc:
        await issuer.verifier().verify(issuer.token(**changes))
    assert exc.value.status == 401


async def test_forged_and_disallowed_algorithms():
    issuer = Issuer()
    other = Issuer()
    forged = other.token()
    verifier = issuer.verifier()
    with pytest.raises(BoundaryError) as exc:
        await verifier.verify(forged)
    assert exc.value.status == 401
    claims = {"sub": str(A)}
    for algorithm, key in [("none", ""), ("HS256", "a" * 32)]:
        with pytest.raises(BoundaryError) as error:
            await verifier.verify(jwt.encode(claims, key, algorithm=algorithm))
        assert error.value.status == 401
    assert issuer.requests == 1


async def test_unknown_key_and_rotation():
    issuer = Issuer()
    verifier = issuer.verifier()
    old_token = issuer.token()
    assert (await verifier.verify(old_token)).subject == A
    issuer.key = ec.generate_private_key(ec.SECP256R1())
    issuer.kid = "rotated"
    with pytest.raises(BoundaryError):
        await verifier.verify(issuer.token())
    assert issuer.requests == 1
    verifier._last_refresh = -float("inf")
    assert (await verifier.verify(issuer.token())).subject == A
    with pytest.raises(BoundaryError):
        await verifier.verify(old_token)
    assert issuer.requests == 2


async def test_key_endpoint_failure_is_closed():
    issuer = Issuer()
    verifier = SupabaseVerifier(
        config(),
        httpx.MockTransport(
            lambda r: httpx.Response(302, headers={"Location": "https://wrong.invalid"})
        ),
    )
    with pytest.raises(BoundaryError) as error:
        await verifier.verify(issuer.token())
    assert error.value.status == 503


async def test_legacy_local_server_verification():
    issuer = Issuer()
    token = jwt.encode(
        jwt.decode(issuer.token(), options={"verify_signature": False}),
        "synthetic-legacy-secret".ljust(32, "-"),
        algorithm="HS256",
    )
    calls = []

    def response(request):
        calls.append(request)
        assert str(request.url) == ISSUER + "/user"
        assert request.headers["authorization"] == "Bearer " + token
        assert request.headers["apikey"] == "sb_publishable_synthetic"
        return httpx.Response(200, json={"id": str(A), "is_anonymous": False})

    verifier = SupabaseVerifier(
        config(
            supabase_jwt_allowed_algs="HS256", supabase_publishable_key="sb_publishable_synthetic"
        ),
        httpx.MockTransport(response),
    )
    assert (await verifier.verify(token)).subject == A
    assert len(calls) == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"supabase_jwt_issuer": "https://wrong.invalid/auth/v1"},
        {
            "supabase_url": "http://wrong.invalid",
            "supabase_jwt_issuer": "http://wrong.invalid/auth/v1",
        },
        {"supabase_jwt_allowed_algs": "none"},
        {"supabase_jwt_allowed_algs": "HS256"},
        {"supabase_publishable_key": "sb_secret_fake"},
        {"app_env": "production", "dev_fixture_mode": True},
        {"app_env": "production"},
        {"mal_api_enabled": True},
    ],
)
def test_auth_configuration_denied(changes):
    with pytest.raises(ValidationError):
        config(**changes)


async def test_api_denies_unverified_credentials(monkeypatch):
    issuer = Issuer()
    monkeypatch.setattr(verification, "get_verifier", lambda: issuer.verifier())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        for headers in (
            {},
            {"Authorization": "Bearer forged.jwt.value"},
            {"Authorization": "Basic abc"},
        ):
            response = await client.get("/v1/me", headers=headers)
            assert response.status_code == 401
            assert response.json()["error"]["code"] == "UNAUTHENTICATED"
            assert response.headers["cache-control"] == "private, no-store"
            assert response.headers["x-request-id"] == response.json()["error"]["request_id"]
        assert (await client.get("/health/live")).status_code == 200


@pytest.mark.postgres
async def test_verified_profiles_and_two_account_isolation(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required")
    db = create_async_engine(url, pool_size=2, max_overflow=0)
    monkeypatch.setattr(profiles, "owned_transaction", partial(owned_transaction, db_engine=db))
    issuer = Issuer()
    verifier = issuer.verifier()
    monkeypatch.setattr(verification, "get_verifier", lambda: verifier)

    def headers(subject):
        return {"Authorization": "Bearer " + issuer.token(subject)}

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await client.get("/v1/me", headers=headers(A))
            second = await client.get("/v1/me", headers=headers(B))
            assert first.status_code == second.status_code == 200
            assert first.json()["user_id"] == str(A)
            assert second.json()["user_id"] == str(B)
            assert (
                await client.post("/v1/me/bootstrap", headers=headers(A), json={"user_id": str(B)})
            ).status_code == 422
            assert (
                await client.post("/v1/me/bootstrap?user_id=" + str(B), headers=headers(A))
            ).status_code == 422
            new_user = uuid4()
            missing = await client.get("/v1/me", headers=headers(new_user))
            assert (
                missing.status_code == 409
                and missing.json()["error"]["code"] == "BOOTSTRAP_REQUIRED"
            )
            created = await asyncio.gather(
                *(client.post("/v1/me/bootstrap", headers=headers(new_user)) for _ in range(2))
            )
            assert all(r.status_code == 200 for r in created)
            assert created[0].json() == created[1].json()
            assert created[0].json()["user_id"] == str(new_user)
            assert created[0].json()["theme"] == "system" and created[0].json()["preferences"] == {}
            assert created[0].json()["revision"] == 1
        for user, own_entry, other_entry, own_private, other_private in (
            (A, ENTRY_A, ENTRY_B, PRIVATE_A, PRIVATE_B),
            (B, ENTRY_B, ENTRY_A, PRIVATE_B, PRIVATE_A),
        ):
            async with owned_transaction(user, db) as session:
                assert await session.scalar(text("SELECT id FROM ani.library_entries")) == own_entry
                assert not await session.scalar(
                    text("SELECT id FROM ani.library_entries WHERE id=:id"), {"id": other_entry}
                )
                assert (
                    await session.scalar(
                        text("SELECT id FROM ani.media_titles WHERE id=:id"), {"id": MANHWA}
                    )
                    == MANHWA
                )
                assert (
                    await session.scalar(
                        text("SELECT id FROM ani.media_titles WHERE id=:id"), {"id": own_private}
                    )
                    == own_private
                )
                assert not await session.scalar(
                    text("SELECT id FROM ani.media_titles WHERE id=:id"), {"id": other_private}
                )
                result = await session.execute(
                    text("UPDATE ani.library_entries SET favorite=true WHERE id=:id"),
                    {"id": other_entry},
                )
                assert result.rowcount == 0
        async with db.connect() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM ani.profiles")) == 0
            assert await connection.scalar(text("SELECT ani.account_id()")) is None
    finally:
        await db.dispose()


@pytest.mark.postgres
async def test_raw_unauthorized_role_and_runtime_guard():
    admin_url = os.getenv("TEST_ADMIN_DATABASE_URL")
    if not admin_url:
        pytest.skip("TEST_ADMIN_DATABASE_URL is required for unauthorized-role probe")
    admin = create_engine(admin_url)
    try:
        with admin.connect() as connection:
            with connection.begin() as transaction:
                # The probe role is created and rolled back inside this disposable test DB.
                role = "ani_probe_" + uuid4().hex
                connection.execute(text(f"CREATE ROLE {role} NOLOGIN"))
                connection.execute(text(f"SET LOCAL ROLE {role}"))
                with pytest.raises(DBAPIError):
                    connection.execute(text("SELECT user_id FROM ani.profiles"))
                transaction.rollback()
    finally:
        admin.dispose()
    privileged = create_async_engine(admin_url)
    try:
        with pytest.raises(RuntimeError, match="Restricted"):
            async with owned_transaction(A, privileged):
                pytest.fail("Privileged database role reached the private operation")
    finally:
        await privileged.dispose()
