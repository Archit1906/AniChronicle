"""Only documented, approved, explicitly selected adapters can be instantiated."""

from functools import lru_cache

from app.config import Settings, settings

from .base import DisabledProvider, MetadataProvider
from .fixture import FixtureProvider
from .wikidata import WikidataProvider


def build_provider(config: Settings) -> MetadataProvider:
    if config.metadata_provider == "fixture" and config.dev_fixture_mode:
        if config.app_env in ("local", "test"):
            return FixtureProvider()
    if (
        config.metadata_provider == "wikidata"
        and config.app_env == "local"
        and config.metadata_live_enabled
        and not config.dev_fixture_mode
    ):
        return WikidataProvider()
    return DisabledProvider()


@lru_cache
def get_provider() -> MetadataProvider:
    return build_provider(settings())
