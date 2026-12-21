"""Offline MAL API contract proof. Live access is disallowed pending permission review."""

import asyncio
import json
import logging
import math
import re
import time
from datetime import UTC, date, datetime
from typing import Any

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
    Provenance,
    ProviderCapabilities,
    SearchPage,
    SearchRequest,
    ShortText,
    SourceIdentity,
)
from .wikidata import MAX_RESPONSE_BYTES, _retry_seconds

LOGGER = logging.getLogger(__name__)
KINDS = (MediaKind.ANIME, MediaKind.MANGA)
COMMON_FIELDS = (
    "id,title,alternative_titles,synopsis,media_type,status,start_date,end_date,"
    "genres,mean,popularity,rank"
)
FIELDS = {
    MediaKind.ANIME: COMMON_FIELDS + ",num_episodes,studios",
    MediaKind.MANGA: COMMON_FIELDS + ",num_chapters,num_volumes,authors{first_name,last_name}",
}
STATUSES = {
    "currently_airing": "ongoing",
    "currently_publishing": "ongoing",
    "finished_airing": "completed",
    "finished": "completed",
    "not_yet_aired": "upcoming",
    "not_yet_published": "upcoming",
}
MAL_ID = re.compile(r"[1-9][0-9]{0,15}\Z")


class Payload(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)


class AlternativeTitles(Payload):
    en: str | None = None
    ja: str | None = None
    synonyms: list[str] | None = None


class Named(Payload):
    name: ShortText


class AuthorNode(Payload):
    first_name: str = ""
    last_name: str = ""


class Author(Payload):
    node: AuthorNode


class Title(Payload):
    id: int = Field(gt=0, le=9_999_999_999_999_999)
    title: ShortText
    alternative_titles: AlternativeTitles | None = None
    synopsis: str | None = Field(default=None, max_length=100_000)
    media_type: str | None = None
    status: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    num_episodes: Count | None = None
    num_chapters: Count | None = None
    num_volumes: Count | None = None
    genres: list[Named] | None = None
    studios: list[Named] | None = None
    authors: list[Author] | None = None
    mean: float | None = Field(default=None, ge=0, le=10, allow_inf_nan=False)
    popularity: Count | None = None
    rank: Count | None = None


class Hit(Payload):
    node: Title


class Paging(Payload):
    next: str | None = None


class Results(Payload):
    data: list[Hit] = Field(max_length=10)
    paging: Paging = Field(default_factory=Paging)


def partial_date(value: str | None) -> str | None:
    if value is None:
        return None
    if not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", value):
        raise MalformedResponse()
    try:
        date.fromisoformat(value + {4: "-01-01", 7: "-01", 10: ""}[len(value)])
    except ValueError:
        raise MalformedResponse() from None
    return value


def names(values: list[Named] | None) -> tuple[str, ...] | None:
    return tuple(dict.fromkeys(x.name for x in values)) if values is not None else None


def normalize(raw: Title, kind: MediaKind) -> NormalizedTitle:
    # Reading search includes non-manga formats. Do not misclassify them.
    if kind == MediaKind.MANGA and raw.media_type not in (None, "manga", "unknown"):
        raise TitleNotFound()
    alt = raw.alternative_titles or AlternativeTitles()
    aliases = tuple(
        dict.fromkeys(
            value.strip()
            for value in (alt.en, alt.ja, *(alt.synonyms or []))
            if value and value.strip() and value.strip() != raw.title and len(value.strip()) <= 300
        )
    )[:20]
    start = partial_date(raw.start_date)
    end = partial_date(raw.end_date)
    status = STATUSES.get(raw.status or "", "unknown")
    complete = status == "completed"
    authors = None
    if raw.authors is not None:
        authors = tuple(
            dict.fromkeys(
                name
                for author in raw.authors
                if (name := f"{author.node.first_name} {author.node.last_name}".strip())
            )
        )
    try:
        return NormalizedTitle.model_validate(
            {
                "identity": SourceIdentity(
                    provider="myanimelist", source_type=kind, source_id=str(raw.id)
                ),
                "display_title": raw.title,
                "original_title": alt.ja or None,
                "aliases": aliases,
                "synopsis": raw.synopsis or None,
                "short_description": (
                    raw.synopsis.strip()
                    if raw.synopsis and 0 < len(raw.synopsis.strip()) <= 300
                    else None
                ),
                "format": raw.media_type if raw.media_type != "unknown" else None,
                "release_status": status,
                "start_date": start,
                "end_date": end,
                "release_year": int(start[:4]) if start else None,
                "reported_episode_count": raw.num_episodes or None
                if kind == MediaKind.ANIME
                else None,
                "reported_chapter_count": raw.num_chapters or None
                if kind == MediaKind.MANGA
                else None,
                "reported_volume_count": raw.num_volumes or None
                if kind == MediaKind.MANGA
                else None,
                "episode_total": raw.num_episodes or None
                if kind == MediaKind.ANIME and complete
                else None,
                "chapter_total": raw.num_chapters or None
                if kind == MediaKind.MANGA and complete
                else None,
                "volume_total": raw.num_volumes or None
                if kind == MediaKind.MANGA and complete
                else None,
                "genres": names(raw.genres),
                "studios": names(raw.studios) if kind == MediaKind.ANIME else None,
                "authors": authors if kind == MediaKind.MANGA else None,
                "source_rating": raw.mean,
                "source_rating_scale": 10 if raw.mean is not None else None,
                "source_popularity": raw.popularity or None,
                "source_rank": raw.rank or None,
                "provenance": Provenance(
                    source_url=f"https://myanimelist.net/{kind.value}/{raw.id}",
                    attribution="MyAnimeList API (synthetic test response)",
                    license="Permission pending; synthetic fixture only",
                    retrieved_at=datetime.now(UTC),
                    classification_evidence=(f"MAL endpoint:{kind.value}",),
                ),
            }
        )
    except ValidationError:
        raise MalformedResponse() from None


class MALTransport:
    """Mock-only asynchronous read client; rate-limit cooldown and at most two attempts."""

    def __init__(self, config: Settings, transport: httpx.MockTransport) -> None:
        if (
            config.app_env != "test"
            or config.mal_api_enabled
            or not isinstance(transport, httpx.MockTransport)
        ):
            raise ValueError("MyAnimeList is available only with a synthetic test transport")
        if not config.mal_client_id.get_secret_value():
            raise ValueError("A synthetic MAL Client ID is required")
        self._config = config
        self._transport = transport
        self._lock = asyncio.Lock()
        self._blocked_until = 0.0

    async def get(
        self, kind: MediaKind, params: dict[str, str | int], source_id: str | None = None
    ) -> dict[str, Any]:
        if kind not in KINDS or (source_id is not None and not MAL_ID.fullmatch(source_id)):
            raise InvalidIdentity()
        path = f"/{kind.value}" + (f"/{source_id}" if source_id else "")
        async with self._lock:
            remaining = self._blocked_until - time.monotonic()
            if remaining > 0:
                raise ProviderThrottled(retry_after=math.ceil(remaining))
            for attempt in range(2):
                try:
                    async with asyncio.timeout(self._config.mal_request_timeout_seconds):
                        async with httpx.AsyncClient(
                            transport=self._transport,
                            timeout=self._config.mal_request_timeout_seconds,
                            follow_redirects=False,
                            trust_env=False,
                            headers={
                                "X-MAL-Client-ID": self._config.mal_client_id.get_secret_value(),
                                "Accept": "application/json",
                            },
                        ) as client:
                            async with client.stream(
                                "GET", self._config.mal_api_base_url + path, params=params
                            ) as response:
                                status = response.status_code
                                retry = _retry_seconds(response.headers.get("Retry-After"))
                                if status == 429 or (status == 503 and retry is not None):
                                    wait = retry or 30
                                    self._blocked_until = time.monotonic() + wait
                                    LOGGER.warning("MyAnimeList synthetic request rate limited")
                                    raise ProviderThrottled(retry_after=wait)
                                if status == 404 and source_id:
                                    raise TitleNotFound()
                                if status in (500, 502, 503, 504) and attempt == 0:
                                    continue
                                if status != 200:
                                    LOGGER.warning("MyAnimeList synthetic request failed")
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
                    LOGGER.warning("MyAnimeList synthetic request timed out or failed")
                    raise ProviderError() from None
                except httpx.HTTPError:
                    raise ProviderError() from None
                except (ValueError, UnicodeError):
                    raise MalformedResponse() from None
                if not isinstance(payload, dict):
                    raise MalformedResponse()
                return payload
        raise ProviderError()


class MyAnimeListProvider(UnsupportedFeatures):
    def __init__(self, transport: MALTransport) -> None:
        self._transport = transport

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider="myanimelist",
            media_types=KINDS,
            search=True,
            detail=True,
            final_totals=True,
            reported_episode_counts=True,
            attribution="MyAnimeList API (synthetic test response)",
        )

    async def _search(
        self, kind: MediaKind, query: str, offset: int, limit: int
    ) -> tuple[list[NormalizedTitle], bool]:
        payload = await self._transport.get(
            kind, {"q": query, "offset": offset, "limit": limit, "fields": FIELDS[kind]}
        )
        try:
            results = Results.model_validate(payload)
        except ValidationError:
            raise MalformedResponse() from None
        if len(results.data) > limit:
            raise MalformedResponse()
        titles = []
        for hit in results.data:
            try:
                titles.append(normalize(hit.node, kind))
            except TitleNotFound:
                continue
        # Never follow a provider-supplied URL; use only the bounded local offset.
        return titles, bool(results.paging.next)

    async def search(self, request: SearchRequest) -> SearchPage:
        if request.media_type is not None and request.media_type not in KINDS:
            raise FeatureUnavailable()
        if request.media_type is not None:
            titles, more = await self._search(
                request.media_type, request.query, request.offset, request.limit
            )
        else:
            # Untyped pages allocate alternating slots to anime and manga.
            # Short or filtered pages may have fewer results, with continuation.
            titles = []
            more = False
            slots = range(request.offset, request.offset + request.limit)
            for index, kind in enumerate(KINDS):
                selected = [slot // 2 for slot in slots if slot % 2 == index]
                if selected:
                    found, continued = await self._search(
                        kind, request.query, selected[0], len(selected)
                    )
                    titles.extend(found)
                    more = more or continued
                else:
                    more = True
        unique: dict[SourceIdentity, NormalizedTitle] = {}
        for title in titles:
            unique.setdefault(title.identity, title)
        next_offset = request.offset + request.limit
        return SearchPage(
            items=tuple(unique.values()),
            next_offset=next_offset if more and next_offset <= 40 else None,
        )

    async def get_title(self, identity: SourceIdentity) -> NormalizedTitle:
        if identity.provider != "myanimelist" or not MAL_ID.fullmatch(identity.source_id):
            raise InvalidIdentity()
        if identity.source_type not in KINDS:
            raise FeatureUnavailable()
        payload = await self._transport.get(
            identity.source_type, {"fields": FIELDS[identity.source_type]}, identity.source_id
        )
        try:
            raw = Title.model_validate(payload)
        except ValidationError:
            raise MalformedResponse() from None
        if str(raw.id) != identity.source_id:
            raise MalformedResponse()
        return normalize(raw, identity.source_type)
