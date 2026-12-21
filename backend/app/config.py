import re
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    app_env: Literal["local", "test", "preview", "production"] = "local"
    database_url: str | None = None
    metadata_provider: Literal["none", "fixture", "wikidata", "myanimelist"] = "none"
    dev_fixture_mode: bool = False
    metadata_live_enabled: bool = False
    mal_client_id: SecretStr = SecretStr("")
    mal_api_enabled: bool = False
    mal_api_base_url: Literal["https://api.myanimelist.net/v2"] = "https://api.myanimelist.net/v2"
    mal_request_timeout_seconds: float = Field(default=8, gt=0, le=15)

    @field_validator("mal_client_id")
    @classmethod
    def validate_mal_client_id(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if raw and not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", raw):
            raise ValueError("Invalid MAL Client ID format")
        return value

    @model_validator(mode="after")
    def validate_deployment(self) -> "Settings":
        if self.mal_api_enabled:
            raise ValueError(
                "MyAnimeList live API permission is pending; keep MAL_API_ENABLED=false"
            )
        if self.app_env in ("preview", "production"):
            if (
                self.dev_fixture_mode
                or self.metadata_live_enabled
                or self.metadata_provider != "none"
            ):
                raise ValueError("Metadata providers are forbidden in deployed environments")
            if not self.database_url:
                raise ValueError("A restricted database URL is required")
            # Auth arrives in 3.4. No preview/production deployment before that gate.
            raise ValueError("Preview/production disabled until authentication gate is verified")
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
