"""Verify Supabase user JWTs before deriving any database account scope."""

import asyncio
import json
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Any
from uuid import UUID

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from fastapi import Depends, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.types import Options

from app.config import Settings, settings

MAX_TOKEN_BYTES = 8192
MAX_AUTH_RESPONSE_BYTES = 65536
JWKS_TTL_SECONDS = 300
JWKS_REFRESH_INTERVAL = 5


class BoundaryError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def unauthenticated() -> BoundaryError:
    return BoundaryError(401, "UNAUTHENTICATED", "Sign in to continue.")


def unavailable() -> BoundaryError:
    return BoundaryError(503, "AUTH_UNAVAILABLE", "Authentication is temporarily unavailable.")


@dataclass(frozen=True)
class AuthenticatedUser:
    subject: UUID
    session_id: UUID


class SupabaseVerifier:
    """A bounded key cache per trusted issuer; unknown keys fail closed."""

    def __init__(
        self,
        config: Settings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not config.auth_enabled:
            raise ValueError("Supabase authentication is not configured")
        self.config = config
        self._transport = transport
        self._keys: dict[tuple[str, str], jwt.PyJWK] = {}
        self._expires = 0.0
        self._last_refresh = -float("inf")
        self._lock = asyncio.Lock()

    async def _request_json(
        self, path: str, headers: dict[str, str] | None = None
    ) -> dict[str, Any]:
        try:
            async with asyncio.timeout(5):
                async with httpx.AsyncClient(
                    transport=self._transport,
                    timeout=5,
                    follow_redirects=False,
                    trust_env=False,
                ) as client:
                    async with client.stream(
                        "GET", self.config.supabase_url + path, headers=headers
                    ) as response:
                        if response.status_code in (401, 403) and headers:
                            raise unauthenticated()
                        if response.status_code != 200:
                            raise unavailable()
                        body = bytearray()
                        async for chunk in response.aiter_bytes():
                            body.extend(chunk)
                            if len(body) > MAX_AUTH_RESPONSE_BYTES:
                                raise unavailable()
            data = json.loads(body)
        except (httpx.HTTPError, TimeoutError, ValueError):
            raise unavailable() from None
        if not isinstance(data, dict):
            raise unavailable()
        return data

    async def _key(self, kid: str, alg: str) -> jwt.PyJWK:
        async with self._lock:
            now = time.monotonic()
            key = self._keys.get((kid, alg))
            if now < self._expires and key is not None:
                return key
            if now - self._last_refresh < JWKS_REFRESH_INTERVAL:
                if now >= self._expires:
                    raise unavailable()
                raise unauthenticated()
            self._last_refresh = now
            payload = await self._request_json("/auth/v1/.well-known/jwks.json")
            raw_keys = payload.get("keys")
            if not isinstance(raw_keys, list) or len(raw_keys) > 32:
                raise unavailable()
            keys: dict[tuple[str, str], jwt.PyJWK] = {}
            for raw in raw_keys:
                if not isinstance(raw, dict):
                    raise unavailable()
                raw_alg = raw.get("alg")
                raw_kid = raw.get("kid")
                if raw_alg not in self.config.jwt_algorithms or raw_alg not in ("RS256", "ES256"):
                    continue
                if (
                    not isinstance(raw_kid, str)
                    or not 1 <= len(raw_kid) <= 128
                    or raw.get("use", "sig") != "sig"
                    or (
                        "key_ops" in raw
                        and (not isinstance(raw["key_ops"], list) or "verify" not in raw["key_ops"])
                    )
                    or "d" in raw
                    or (raw_alg == "ES256" and (raw.get("kty"), raw.get("crv")) != ("EC", "P-256"))
                    or (raw_alg == "RS256" and raw.get("kty") != "RSA")
                    or (raw_kid, raw_alg) in keys
                ):
                    raise unavailable()
                try:
                    public_key = jwt.PyJWK.from_dict(raw, algorithm=raw_alg)
                    if raw_alg == "RS256" and (
                        not isinstance(public_key.key, RSAPublicKey)
                        or public_key.key.key_size < 2048
                    ):
                        raise unavailable()
                    keys[(raw_kid, raw_alg)] = public_key
                except (jwt.PyJWTError, ValueError, TypeError):
                    raise unavailable() from None
            self._keys = keys
            self._expires = time.monotonic() + JWKS_TTL_SECONDS
            key = keys.get((kid, alg))
            if key is None:
                raise unauthenticated()
            return key

    async def verify(self, token: str) -> AuthenticatedUser:
        if len(token) > MAX_TOKEN_BYTES or token.count(".") != 2:
            raise unauthenticated()
        try:
            header = jwt.get_unverified_header(token)
            alg = header.get("alg")
            kid = header.get("kid")
            if alg not in self.config.jwt_algorithms:
                raise unauthenticated()
            options: Options = {
                "require": [
                    "iss",
                    "aud",
                    "sub",
                    "exp",
                    "iat",
                    "role",
                    "session_id",
                    "is_anonymous",
                ],
                "verify_exp": True,
                "verify_nbf": True,
                "verify_iat": True,
                "verify_iss": True,
                "verify_aud": True,
                "verify_sub": True,
                "strict_aud": True,
            }
            if alg == "HS256":
                # Legacy local Auth validates the actual token signature server-side.
                # Only decode claims after this trusted lookup succeeds and bind the subject.
                actual = await self._request_json(
                    "/auth/v1/user",
                    {
                        "Authorization": f"Bearer {token}",
                        "apikey": self.config.supabase_publishable_key.get_secret_value(),
                    },
                )
                options["verify_signature"] = False
                key: Any = None
            else:
                if not isinstance(kid, str) or not 1 <= len(kid) <= 128:
                    raise unauthenticated()
                key = (await self._key(kid, alg)).key
            claims = jwt.decode(
                token,
                key,
                algorithms=[alg],
                issuer=self.config.supabase_jwt_issuer,
                audience=self.config.supabase_jwt_audience,
                options=options,
            )
            if claims["role"] != "authenticated" or claims["is_anonymous"] is not False:
                raise unauthenticated()
            if any(type(claims[name]) is not int for name in ("iat", "exp")):
                raise unauthenticated()
            if "nbf" in claims and type(claims["nbf"]) is not int:
                raise unauthenticated()
            subject = UUID(claims["sub"])
            session_id = UUID(claims["session_id"])
            if subject.int == 0 or session_id.int == 0:
                raise unauthenticated()
            if alg == "HS256" and (
                actual.get("id") != str(subject) or actual.get("is_anonymous") is not False
            ):
                raise unauthenticated()
            return AuthenticatedUser(subject, session_id)
        except (jwt.PyJWTError, ValueError, TypeError, KeyError, AttributeError):
            raise unauthenticated() from None


@lru_cache
def get_verifier() -> SupabaseVerifier:
    config = settings()
    if not config.auth_enabled:
        raise unavailable()
    return SupabaseVerifier(config)


bearer_scheme = HTTPBearer(auto_error=False, scheme_name="SupabaseBearer", bearerFormat="JWT")


async def authenticated_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_scheme)],
) -> AuthenticatedUser:
    values = request.headers.getlist("authorization")
    if credentials is None or len(values) != 1:
        raise unauthenticated()
    parts = values[0].split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise unauthenticated()
    verifier = get_verifier()
    return await verifier.verify(parts[1])


User = Annotated[AuthenticatedUser, Depends(authenticated_user)]
