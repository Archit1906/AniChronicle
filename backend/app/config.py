import base64
import json
import re
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    app_env: Literal["local", "test", "preview", "production"] = "local"
    database_url: str | None = Field(default=None, repr=False)
    metadata_provider: Literal["none", "fixture", "wikidata", "myanimelist", "kitsu"] = "none"
    dev_fixture_mode: bool = False
    metadata_live_enabled: bool = False
    mal_client_id: SecretStr = SecretStr("")
    mal_api_enabled: bool = False
    mal_api_base_url: Literal["https://api.myanimelist.net/v2"] = "https://api.myanimelist.net/v2"
    mal_request_timeout_seconds: float = Field(default=8, gt=0, le=15)
    kitsu_api_enabled: bool = False
    kitsu_api_base_url: Literal["https://kitsu.app/api/edge"] = "https://kitsu.app/api/edge"
    kitsu_request_timeout_seconds: float = Field(default=8, gt=0, le=15)
    supabase_url: str = ""
    supabase_jwt_issuer: str = ""
    supabase_jwt_audience: Literal["authenticated"] = "authenticated"
    supabase_jwt_allowed_algs: str = "ES256,RS256"
    supabase_publishable_key: SecretStr = SecretStr("")

    @property
    def auth_enabled(self) -> bool:
        return bool(self.supabase_url)

    @property
    def jwt_algorithms(self) -> tuple[str, ...]:
        return tuple(part.strip() for part in self.supabase_jwt_allowed_algs.split(","))

    def validate_auth(self) -> None:
        algorithms = self.jwt_algorithms
        if not algorithms or set(algorithms) - {"ES256", "RS256", "HS256"}:
            raise ValueError("Unsupported Supabase JWT signing algorithm")
        if not self.supabase_url:
            if self.supabase_jwt_issuer or self.supabase_publishable_key.get_secret_value():
                raise ValueError("Incomplete Supabase configuration")
            return
        origin = urlsplit(self.supabase_url)
        local = origin.hostname in {"localhost", "127.0.0.1", "::1"}
        if (
            not origin.hostname
            or origin.username
            or origin.password
            or origin.path
            or origin.query
            or origin.fragment
            or "\\" in self.supabase_url
            or not (origin.scheme == "https" or (local and origin.scheme == "http"))
            or (local and self.app_env not in ("local", "test"))
            or self.supabase_jwt_issuer != f"{self.supabase_url}/auth/v1"
        ):
            raise ValueError("Supabase requires a trusted origin and matching issuer")
        if "HS256" in algorithms and (
            not local
            or self.app_env not in ("local", "test")
            or not self.supabase_publishable_key.get_secret_value()
        ):
            raise ValueError("Legacy verification requires local Supabase and a publishable key")
        key = self.supabase_publishable_key.get_secret_value()
        if key and not key.startswith("sb_publishable_"):
            # Legacy anon API keys are JWT-shaped; inspect only to reject privileged keys.
            # This check never authenticates a user or validates a session.
            try:
                part = key.split(".")[1]
                payload = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
                if payload.get("role") != "anon":
                    raise ValueError
            except (ValueError, IndexError, AttributeError):
                raise ValueError("Only a Supabase publishable or anon key is allowed") from None

    @field_validator("mal_client_id")
    @classmethod
    def validate_mal_client_id(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if raw and not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", raw):
            raise ValueError("Invalid MAL Client ID format")
        return value

    @model_validator(mode="after")
    def validate_deployment(self) -> "Settings":
        self.validate_auth()
        if self.mal_api_enabled:
            raise ValueError(
                "MyAnimeList live API permission is pending; keep MAL_API_ENABLED=false"
            )
        if self.kitsu_api_enabled:
            raise ValueError("Kitsu live API permission is pending; keep KITSU_API_ENABLED=false")
        if self.app_env in ("preview", "production"):
            if (
                self.dev_fixture_mode
                or self.metadata_live_enabled
                or self.metadata_provider != "none"
            ):
                raise ValueError("Metadata providers are forbidden in deployed environments")
            if not self.database_url:
                raise ValueError("A restricted database URL is required")
            # Local Auth is verified; managed deployment has a separate gate.
            raise ValueError("Preview/production disabled until hosted security is verified")
        if self.metadata_provider == "fixture" and not self.dev_fixture_mode:
            raise ValueError("Fixture mode requires an explicit local/test opt-in")
        if self.metadata_provider == "wikidata" and (
            self.app_env != "local" or not self.metadata_live_enabled or self.dev_fixture_mode
        ):
            raise ValueError("Wikidata requires exclusive local live-provider opt-in")
        if self.metadata_live_enabled and self.metadata_provider != "wikidata":
            raise ValueError("Live metadata opt-in requires the approved Wikidata provider")
        return self


@lru_cache
def settings() -> Settings:
    return Settings()
