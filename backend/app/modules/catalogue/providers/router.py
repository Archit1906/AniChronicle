"""Local-only, non-persistent engineering proof. Not the public catalogue API."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response
from pydantic import ValidationError

from app.contracts.errors import error_responses

from .base import InvalidSearch, MetadataProvider
from .models import (
    MediaKind,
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
from .registry import get_provider


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/v1/dev/metadata",
    tags=["Development metadata proof"],
    dependencies=[Depends(no_store)],
    responses=error_responses(404, 422, 429, 501, 503),
)
Provider = Annotated[MetadataProvider, Depends(get_provider)]
Offset = Annotated[int, Query(ge=0, le=40)]
Limit = Annotated[int, Query(ge=1, le=10)]
Source = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,80}$")]
ProviderName = Literal["fixture", "wikidata", "myanimelist", "kitsu"]


def identity(provider: ProviderName, media_type: MediaKind, source_id: str) -> SourceIdentity:
    return SourceIdentity(provider=provider, source_type=media_type, source_id=source_id)


@router.get("/provider")
async def status(adapter: Provider) -> ProviderCapabilities:
    return adapter.capabilities()


@router.get("/search")
async def search(
    adapter: Provider,
    q: Annotated[str, Query(min_length=2, max_length=120)],
    media_type: MediaKind | None = None,
    offset: Offset = 0,
    limit: Limit = 10,
) -> SearchPage:
    try:
        request = SearchRequest(query=q, media_type=media_type, offset=offset, limit=limit)
    except ValidationError as exc:
        raise InvalidSearch() from exc
    return await adapter.search(request)


@router.get("/titles/{provider}/{media_type}/{source_id}")
async def detail(
    adapter: Provider, provider: ProviderName, media_type: MediaKind, source_id: Source
) -> NormalizedTitle:
    return await adapter.get_title(identity(provider, media_type, source_id))


@router.get("/titles/{provider}/{media_type}/{source_id}/units")
async def units(
    adapter: Provider,
    provider: ProviderName,
    media_type: MediaKind,
    source_id: Source,
    offset: Offset = 0,
    limit: Limit = 10,
) -> UnitPage:
    return await adapter.list_units(
        identity(provider, media_type, source_id), PageRequest(offset=offset, limit=limit)
    )


@router.get("/titles/{provider}/{media_type}/{source_id}/relations")
async def relations(
    adapter: Provider,
    provider: ProviderName,
    media_type: MediaKind,
    source_id: Source,
    offset: Offset = 0,
    limit: Limit = 10,
) -> RelationPage:
    return await adapter.list_related(
        identity(provider, media_type, source_id), PageRequest(offset=offset, limit=limit)
    )


@router.get("/releases")
async def releases(adapter: Provider, offset: Offset = 0, limit: Limit = 10) -> ReleasePage:
    return await adapter.list_upcoming_releases(PageRequest(offset=offset, limit=limit))
