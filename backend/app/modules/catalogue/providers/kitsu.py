"""Kitsu JSON:API adapter. Only original synthetic transports are permitted."""

import asyncio
import json
import math
import re
import time
from datetime import UTC, date, datetime
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.config import Settings

from .base import (
    FeatureUnavailable,
    InvalidIdentity,
    MalformedResponse,
    ProviderError,
    ProviderThrottled,
    TitleNotFound,
    UnsupportedFeatures,
)
from .models import (
    Count,
    MediaKind,
    NormalizedTitle,
    NormalizedUnit,
    PageRequest,
    Provenance,
    ProviderCapabilities,
    RelatedTitle,
    RelationPage,
    SearchPage,
    SearchRequest,
    SourceIdentity,
    UnitPage,
)
from .wikidata import MAX_RESPONSE_BYTES, _retry_seconds

KITSU_ID = re.compile(r"[1-9][0-9]{0,15}\Z")
RESOURCE_KINDS = (MediaKind.ANIME, MediaKind.MANGA)
READING_TYPES = {
    "manga": MediaKind.MANGA,
    "manhwa": MediaKind.MANHWA,
    "manhua": MediaKind.MANHUA,
}
STATUSES: dict[str, Literal["ongoing", "completed", "upcoming", "unknown"]] = {
    "current": "ongoing",
    "finished": "completed",
    "upcoming": "upcoming",
    "unreleased": "upcoming",
    "tba": "upcoming",
}
ATTRIBUTION = "Kitsu API (synthetic test response)"
PATH_PATTERN = re.compile(r"/(?:anime|manga)(?:/[1-9][0-9]{0,15}(?:/episodes)?)?\Z")


class Payload(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)


class Linkage(Payload):
    id: str = Field(pattern=r"^[1-9][0-9]{0,15}$")
    type: str = Field(min_length=1, max_length=50)


class Relationship(Payload):
    data: Linkage | list[Linkage] | None = None


class Resource(Linkage):
    attributes: dict[str, Any] = Field(default_factory=dict)
    relationships: dict[str, Relationship] = Field(default_factory=dict)


class Links(Payload):
    next: str | None = None


class Collection(Payload):
    data: list[Resource] = Field(max_length=10)
    included: list[Resource] = Field(default_factory=list, max_length=500)
    links: Links = Field(default_factory=Links)


class Detail(Payload):
    data: Resource
    included: list[Resource] = Field(default_factory=list, max_length=500)


class MediaAttributes(Payload):
    canonicalTitle: str | None = None
    titles: dict[str, str | None] | None = None
    abbreviatedTitles: list[str] | None = None
    synopsis: str | None = Field(default=None, max_length=100_000)
    description: str | None = Field(default=None, max_length=100_000)
    subtype: str | None = None
    status: str | None = None
    startDate: str | None = None
    endDate: str | None = None
    episodeCount: Count | None = None
    episodeLength: Count | None = None
    chapterCount: Count | None = None
    volumeCount: Count | None = None
    averageRating: str | float | None = None
    popularityRank: Count | None = None
    ratingRank: Count | None = None
    posterImage: dict[str, Any] | None = None
    coverImage: dict[str, Any] | None = None


class EpisodeAttributes(Payload):
    canonicalTitle: str | None = None
    number: Count | None = None
    airDate: str | None = None
    length: Count | None = None


def text_value(value: str | None, limit: int = 300) -> str | None:
    return value.strip() if value and 0 < len(value.strip()) <= limit else None


def date_value(value: str | None) -> str | None:
    if value is None:
        return None
    # The public resource schema describes dates, not inferred dates.
    if not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", value):
        return None
    try:
        date.fromisoformat(value + {4: "-01-01", 7: "-01", 10: ""}[len(value)])
    except ValueError:
        return None
    return value


def rating_value(value: str | float | None) -> float | None:
    try:
        rating = float(value) if value is not None else None
    except ValueError:
        return None
    return rating if rating is not None and math.isfinite(rating) and 10 <= rating <= 100 else None


def artwork_reference(images: dict[str, Any] | None) -> str | None:
    if not images:
        return None
    for size in ("original", "large", "medium", "small", "tiny"):
        value = images.get(size)
        if not isinstance(value, str) or len(value) > 2048:
            continue
        try:
            parsed = urlsplit(value)
            if (
                parsed.scheme == "https"
                and parsed.hostname in ("media.kitsu.io", "media.kitsu.app")
                and parsed.port is None
                and not parsed.username
                and not parsed.password
                and not parsed.query
                and not parsed.fragment
                and parsed.path.startswith("/")
                and "\\" not in value
                and not any(char.isspace() for char in value)
            ):
                return value
        except ValueError:
            continue
    return None


def linked_names(
    resource: Resource, included: list[Resource], relationship: str, field: str
) -> tuple[str, ...] | None:
    link = resource.relationships.get(relationship)
    if link is None or not isinstance(link.data, list):
        return None
    index = {(item.type, item.id): item for item in included}
    names: list[str] = []
    for member in link.data:
        if member.type != relationship:
            raise MalformedResponse()
        item = index.get((member.type, member.id))
        value = item.attributes.get(field) if item else None
        if isinstance(value, str) and (name := text_value(value)):
            names.append(name)
    # An unresolved relationship is unknown. Known explicit emptiness is empty.
    if link.data and not names:
        return None
    return tuple(dict.fromkeys(names))[:50]


def identity(resource: Resource) -> SourceIdentity:
    if resource.type not in ("anime", "manga"):
        raise MalformedResponse()
    return SourceIdentity(
        provider="kitsu", source_type=MediaKind(resource.type), source_id=resource.id
    )


def normalize(resource: Resource, included: list[Resource]) -> NormalizedTitle:
    source = identity(resource)
    try:
        raw = MediaAttributes.model_validate(resource.attributes)
        localized = raw.titles or {}
        names = [
            raw.canonicalTitle,
            localized.get("en"),
            localized.get("en_jp"),
            localized.get("ja_jp"),
            *[value for _, value in sorted(localized.items())],
            *(raw.abbreviatedTitles or []),
        ]
        normalized_names = tuple(dict.fromkeys(name for v in names if (name := text_value(v))))
        if not normalized_names:
            raise TitleNotFound()
        primary, *alternatives = normalized_names
        anime = source.source_type == MediaKind.ANIME
        subtype = text_value(raw.subtype, 50)
        # Only explicit subtype is evidence for regional reading classification.
        # Generic manga collection membership and localized titles do not establish origin.
        kind = (
            MediaKind.ANIME
            if anime
            else READING_TYPES.get((subtype or "").lower(), MediaKind.UNCLASSIFIED)
        )
        status = STATUSES.get(raw.status or "", "unknown")
        complete = status == "completed"
        start = date_value(raw.startDate)
        end = date_value(raw.endDate)
        score = rating_value(raw.averageRating)
        synopsis = text_value(raw.description, 100_000) or text_value(raw.synopsis, 100_000)
        episodes = (raw.episodeCount or None) if anime else None
        chapters = (raw.chapterCount or None) if not anime else None
        volumes = (raw.volumeCount or None) if not anime else None
        evidence = [f"Kitsu resource:{resource.type}"]
        if subtype:
            evidence.append(f"Kitsu subtype:{subtype}")
        return NormalizedTitle(
            identity=source,
            media_kind=kind,
            display_title=primary,
            original_title=text_value(localized.get("ja_jp")),
            aliases=tuple(alternatives[:20]),
            synopsis=synopsis,
            short_description=text_value(synopsis),
            format=subtype,
            release_status=status,
            start_date=start,
            end_date=end,
            release_year=int(start[:4]) if start else None,
            reported_episode_count=episodes,
            reported_chapter_count=chapters,
            reported_volume_count=volumes,
            episode_total=episodes if complete else None,
            chapter_total=chapters if complete else None,
            volume_total=volumes if complete else None,
            episode_duration_minutes=(raw.episodeLength or None) if anime else None,
            categories=linked_names(resource, included, "categories", "title"),
            genres=linked_names(resource, included, "genres", "name"),
            source_rating=score,
            source_rating_scale=100 if score is not None else None,
            source_popularity=raw.popularityRank or None,
            source_rank=raw.ratingRank or None,
            poster_reference=artwork_reference(raw.posterImage),
            banner_reference=artwork_reference(raw.coverImage),
            provenance=Provenance(
                source_url=f"https://kitsu.app/api/edge/{resource.type}/{resource.id}",
                attribution=ATTRIBUTION,
                license="Permission pending; synthetic fixture only",
                retrieved_at=datetime.now(UTC),
                classification_evidence=tuple(evidence),
            ),
        )
    except ValidationError:
        raise MalformedResponse() from None


class KitsuTransport:
    """Bounded, serialized mock HTTP transport; no network constructor exists."""

    def __init__(self, config: Settings, transport: httpx.MockTransport) -> None:
        if (
            config.app_env != "test"
            or not config.dev_fixture_mode
            or config.kitsu_api_enabled
            or not isinstance(transport, httpx.MockTransport)
        ):
            raise ValueError("Kitsu requires an explicit synthetic test transport")
        self._config = config
        self._transport = transport
        self._lock = asyncio.Lock()
        self._blocked_until = 0.0

    async def get(self, path: str, params: dict[str, str | int]) -> dict[str, Any]:
        if not PATH_PATTERN.fullmatch(path):
            raise InvalidIdentity()
        async with self._lock:
            remaining = self._blocked_until - time.monotonic()
            if remaining > 0:
                raise ProviderThrottled(retry_after=math.ceil(remaining))
            for attempt in range(2):
                try:
                    async with asyncio.timeout(self._config.kitsu_request_timeout_seconds):
                        async with httpx.AsyncClient(
                            transport=self._transport,
                            timeout=self._config.kitsu_request_timeout_seconds,
                            follow_redirects=False,
                            trust_env=False,
                            headers={
                                "Accept": "application/vnd.api+json",
                                "User-Agent": "AniChronicles (synthetic Kitsu integration test)",
                            },
                        ) as client:
                            async with client.stream(
                                "GET", self._config.kitsu_api_base_url + path, params=params
                            ) as response:
                                status = response.status_code
                                retry = _retry_seconds(response.headers.get("Retry-After"))
                                if status == 429 or (status == 503 and retry is not None):
                                    wait = min(retry or 30, 86400)
                                    self._blocked_until = time.monotonic() + wait
                                    raise ProviderThrottled(retry_after=wait)
                                if status == 404:
                                    raise TitleNotFound()
                                if status in (500, 502, 503, 504) and attempt == 0:
                                    continue
                                if status != 200:
                                    raise ProviderError()
                                body = bytearray()
                                async for chunk in response.aiter_bytes():
                                    body.extend(chunk)
                                    if len(body) > MAX_RESPONSE_BYTES:
                                        raise MalformedResponse()
                        payload = json.loads(body)
                except (httpx.TimeoutException, httpx.NetworkError, TimeoutError):
                    if attempt == 0:
                        continue
                    raise ProviderError() from None
                except httpx.HTTPError:
                    raise ProviderError() from None
                except (ValueError, UnicodeError):
                    raise MalformedResponse() from None
                if not isinstance(payload, dict):
                    raise MalformedResponse()
                return payload
        raise ProviderError()


def next_offset(offset: int, limit: int, more: bool) -> int | None:
    following = offset + limit
    return following if more and following <= 40 else None


def page_params(offset: int, limit: int) -> dict[str, str | int]:
    return {"page[offset]": offset, "page[limit]": limit}


class KitsuProvider(UnsupportedFeatures):
    def __init__(self, transport: KitsuTransport) -> None:
        self._transport = transport

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider="kitsu",
            media_types=tuple(MediaKind),
            search=True,
            detail=True,
            units=True,
            relations=True,
            final_totals=True,
            reported_episode_counts=True,
            attribution=ATTRIBUTION,
        )

    @staticmethod
    def _source_path(source: SourceIdentity) -> str:
        if (
            source.provider != "kitsu"
            or source.source_type not in RESOURCE_KINDS
            or not KITSU_ID.fullmatch(source.source_id)
        ):
            raise InvalidIdentity()
        return f"/{source.source_type.value}/{source.source_id}"

    async def _collection(self, path: str, params: dict[str, str | int], limit: int) -> Collection:
        payload = await self._transport.get(path, params)
        try:
            result = Collection.model_validate(payload)
        except ValidationError:
            raise MalformedResponse() from None
        if len(result.data) > limit:
            raise MalformedResponse()
        return result

    async def _search(
        self, kind: MediaKind, query: str, offset: int, limit: int
    ) -> tuple[list[NormalizedTitle], bool]:
        collection = await self._collection(
            f"/{kind.value}",
            {
                **page_params(offset, limit),
                "filter[text]": query,
                "include": "categories,genres",
            },
            limit,
        )
        titles = []
        for item in collection.data:
            if item.type != kind.value:
                raise MalformedResponse()
            try:
                titles.append(normalize(item, collection.included))
            except TitleNotFound:
                continue
        # Use the local offset only; never follow a response-supplied URL.
        return titles, bool(collection.links.next)

    async def search(self, request: SearchRequest) -> SearchPage:
        titles: list[NormalizedTitle]
        more: bool
        if request.media_type is not None:
            resource = MediaKind.ANIME if request.media_type == MediaKind.ANIME else MediaKind.MANGA
            titles, more = await self._search(
                resource, request.query, request.offset, request.limit
            )
            titles = [title for title in titles if title.media_kind == request.media_type]
        else:
            titles = []
            more = False
            slots = range(request.offset, request.offset + request.limit)
            for index, resource in enumerate(RESOURCE_KINDS):
                selected = [slot // 2 for slot in slots if slot % 2 == index]
                if selected:
                    found, continued = await self._search(
                        resource, request.query, selected[0], len(selected)
                    )
                    titles.extend(found)
                    more = more or continued
                else:
                    more = True
        unique: dict[SourceIdentity, NormalizedTitle] = {}
        for title in titles:
            unique.setdefault(title.identity, title)
        return SearchPage(
            items=tuple(unique.values()),
            next_offset=next_offset(request.offset, request.limit, more),
        )

    async def get_title(self, source: SourceIdentity) -> NormalizedTitle:
        payload = await self._transport.get(
            self._source_path(source), {"include": "categories,genres"}
        )
        try:
            result = Detail.model_validate(payload)
        except ValidationError:
            raise MalformedResponse() from None
        if identity(result.data) != source:
            raise MalformedResponse()
        return normalize(result.data, result.included)

    async def list_units(self, source: SourceIdentity, page: PageRequest) -> UnitPage:
        path = self._source_path(source)
        if source.source_type != MediaKind.ANIME:
            raise FeatureUnavailable()
        result = await self._collection(
            path + "/episodes",
            {**page_params(page.offset, page.limit), "sort": "number"},
            page.limit,
        )
        units: dict[str, NormalizedUnit] = {}
        for item in result.data:
            if item.type != "episodes":
                raise MalformedResponse()
            linked = item.relationships.get("media")
            if linked is not None and (
                not isinstance(linked.data, Linkage)
                or linked.data.type != "anime"
                or linked.data.id != source.source_id
            ):
                raise MalformedResponse()
            try:
                raw = EpisodeAttributes.model_validate(item.attributes)
            except ValidationError:
                raise MalformedResponse() from None
            if raw.number is None:
                continue
            air_date = date_value(raw.airDate)
            units.setdefault(
                item.id,
                NormalizedUnit(
                    unit_key=item.id,
                    kind="episode",
                    display_label=str(raw.number),
                    order_key=raw.number,
                    title=text_value(raw.canonicalTitle),
                    air_date=date.fromisoformat(air_date)
                    if air_date and len(air_date) == 10
                    else None,
                    duration_minutes=raw.length or None,
                ),
            )
        return UnitPage(
            items=tuple(sorted(units.values(), key=lambda unit: (unit.order_key, unit.unit_key))),
            next_offset=next_offset(page.offset, page.limit, bool(result.links.next)),
            # A finite page or a reported count cannot establish an exhaustive catalogue.
            complete_list=False,
        )

    async def list_related(self, source: SourceIdentity, page: PageRequest) -> RelationPage:
        payload = await self._transport.get(
            self._source_path(source), {"include": "mediaRelationships.destination"}
        )
        try:
            result = Detail.model_validate(payload)
        except ValidationError:
            raise MalformedResponse() from None
        if identity(result.data) != source:
            raise MalformedResponse()
        linked = result.data.relationships.get("mediaRelationships")
        if linked is None or not isinstance(linked.data, list):
            raise FeatureUnavailable()
        index = {(item.type, item.id): item for item in result.included}
        relations: dict[tuple[SourceIdentity, str], RelatedTitle] = {}
        for link in linked.data:
            if link.type != "mediaRelationships":
                raise MalformedResponse()
            item = index.get((link.type, link.id))
            if item is None:
                continue
            destination = item.relationships.get("destination")
            role = item.attributes.get("role")
            if (
                destination is None
                or not isinstance(destination.data, Linkage)
                or destination.data.type not in ("anime", "manga")
                or not isinstance(role, str)
                or not text_value(role, 80)
            ):
                continue
            related = SourceIdentity(
                provider="kitsu",
                source_type=MediaKind(destination.data.type),
                source_id=destination.data.id,
            )
            relations.setdefault((related, role), RelatedTitle(identity=related, relationship=role))
        ordered = list(relations.values())
        end = page.offset + page.limit
        return RelationPage(
            items=tuple(ordered[page.offset : end]),
            next_offset=next_offset(page.offset, page.limit, end < len(ordered)),
        )
