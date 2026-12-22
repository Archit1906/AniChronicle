"""Only documented, approved, explicitly selected adapters can be instantiated."""

from functools import lru_cache

import httpx

from app.config import Settings, settings

from .base import (
    DisabledProvider,
    InvalidIdentity,
    MetadataProvider,
    ProviderError,
    UnsupportedFeatures,
)
from .fixture import FixtureProvider
from .kitsu import KitsuProvider, KitsuTransport
from .models import (
    NormalizedTitle,
    PageRequest,
    ProviderCapabilities,
    RelationPage,
    SearchPage,
    SearchRequest,
    SourceIdentity,
    UnitPage,
)
from .myanimelist import MALTransport, MyAnimeListProvider
from .wikidata import WikidataProvider, WikiTransport


class PreferredProvider(UnsupportedFeatures):
    """Switch search sources on availability failures; details use exact provenance."""

    def __init__(self, preferred: MetadataProvider, fallback: MetadataProvider) -> None:
        self.preferred = preferred
        self.fallback = fallback

    def capabilities(self) -> ProviderCapabilities:
        return self.preferred.capabilities()

    async def search(self, request: SearchRequest) -> SearchPage:
        if (
            request.media_type
            and request.media_type not in self.preferred.capabilities().media_types
        ):
            return await self.fallback.search(request)
        try:
            return await self.preferred.search(request)
        except ProviderError as exc:
            # Validation problems remain visible; switch only for unavailable providers.
            if exc.status_code not in (429, 503):
                raise
            return await self.fallback.search(request)

    def source_provider(self, identity: SourceIdentity) -> MetadataProvider:
        for provider in (self.preferred, self.fallback):
            if identity.provider == provider.capabilities().provider:
                return provider
        raise InvalidIdentity()

    async def get_title(self, identity: SourceIdentity) -> NormalizedTitle:
        return await self.source_provider(identity).get_title(identity)

    async def list_units(self, identity: SourceIdentity, page: PageRequest) -> UnitPage:
        return await self.source_provider(identity).list_units(identity, page)

    async def list_related(self, identity: SourceIdentity, page: PageRequest) -> RelationPage:
        return await self.source_provider(identity).list_related(identity, page)


def build_provider(
    config: Settings,
    *,
    mal_transport: httpx.MockTransport | None = None,
    kitsu_transport: httpx.MockTransport | None = None,
    wikidata_transport: httpx.MockTransport | None = None,
) -> MetadataProvider:
    if (
        config.metadata_provider == "kitsu"
        and config.app_env == "test"
        and config.dev_fixture_mode
        and not config.kitsu_api_enabled
        and isinstance(kitsu_transport, httpx.MockTransport)
    ):
        kitsu = KitsuProvider(KitsuTransport(config, kitsu_transport))
        if isinstance(wikidata_transport, httpx.MockTransport):
            return PreferredProvider(kitsu, WikidataProvider(WikiTransport(wikidata_transport)))
        return kitsu
    if (
        config.metadata_provider == "myanimelist"
        and config.app_env == "test"
        and config.dev_fixture_mode
        and not config.mal_api_enabled
        and mal_transport is not None
    ):
        mal = MyAnimeListProvider(MALTransport(config, mal_transport))
        if isinstance(wikidata_transport, httpx.MockTransport):
            return PreferredProvider(mal, WikidataProvider(WikiTransport(wikidata_transport)))
        return mal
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
