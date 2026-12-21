from typing import Protocol

from .models import (
    NormalizedTitle,
    PageRequest,
    ProviderCapabilities,
    RelationPage,
    ReleasePage,
    SearchPage,
    SearchRequest,
    SourceIdentity,
    UnitPage,
)


class ProviderError(Exception):
    code = "PROVIDER_UNAVAILABLE"
    public_message = "Metadata provider is temporarily unavailable."
    status_code = 503

    def __init__(self, retry_after: int | None = None) -> None:
        super().__init__(self.public_message)
        self.retry_after = retry_after


class ProviderDisabled(ProviderError):
    code = "PROVIDER_DISABLED"
    public_message = "No metadata provider is enabled. Manual tracking remains planned."


class FeatureUnavailable(ProviderError):
    code = "FEATURE_UNAVAILABLE"
    public_message = "This provider does not support the requested metadata feature."
    status_code = 501


class TitleNotFound(ProviderError):
    code = "TITLE_NOT_FOUND"
    public_message = "No reliably classified title matches that source identity."
    status_code = 404


class InvalidIdentity(ProviderError):
    code = "INVALID_IDENTITY"
    public_message = "The source identity is invalid for the selected provider."
    status_code = 422


class InvalidSearch(ProviderError):
    code = "INVALID_SEARCH"
    public_message = "Enter a non-blank search query of at least two characters."
    status_code = 422


class ProviderThrottled(ProviderError):
    code = "RATE_LIMITED"
    public_message = "Metadata requests are temporarily rate limited."
    status_code = 429


class MalformedResponse(ProviderError):
    code = "INVALID_PROVIDER_RESPONSE"
    public_message = "The provider returned unexpected data. Please try again later."


class MetadataProvider(Protocol):
    def capabilities(self) -> ProviderCapabilities: ...
    async def search(self, request: SearchRequest) -> SearchPage: ...
    async def get_title(self, identity: SourceIdentity) -> NormalizedTitle: ...
    async def list_units(self, identity: SourceIdentity, page: PageRequest) -> UnitPage: ...
    async def list_related(self, identity: SourceIdentity, page: PageRequest) -> RelationPage: ...
    async def list_upcoming_releases(self, page: PageRequest) -> ReleasePage: ...


class UnsupportedFeatures:
    """Opt-in capabilities: unsupported lists raise a typed error, not a false empty list."""

    async def list_units(self, identity: SourceIdentity, page: PageRequest) -> UnitPage:
        raise FeatureUnavailable()

    async def list_related(self, identity: SourceIdentity, page: PageRequest) -> RelationPage:
        raise FeatureUnavailable()

    async def list_upcoming_releases(self, page: PageRequest) -> ReleasePage:
        raise FeatureUnavailable()


class DisabledProvider(UnsupportedFeatures):
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(provider="none")

    async def search(self, request: SearchRequest) -> SearchPage:
        raise ProviderDisabled()

    async def get_title(self, identity: SourceIdentity) -> NormalizedTitle:
        raise ProviderDisabled()

    async def list_units(self, identity: SourceIdentity, page: PageRequest) -> UnitPage:
        raise ProviderDisabled()

    async def list_related(self, identity: SourceIdentity, page: PageRequest) -> RelationPage:
        raise ProviderDisabled()

    async def list_upcoming_releases(self, page: PageRequest) -> ReleasePage:
        raise ProviderDisabled()
