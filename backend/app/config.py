from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: Literal["local", "test", "preview", "production"] = "local"
    database_url: str | None = None
    metadata_provider: Literal["none", "fixture", "wikidata"] = "none"
    dev_fixture_mode: bool = False
    metadata_live_enabled: bool = False

    @model_validator(mode="after")
    def validate_deployment(self) -> "Settings":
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
