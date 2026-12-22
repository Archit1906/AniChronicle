"""Normalized, transient candidates. These are never internal catalogue IDs."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
SourceId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,80}$")]
Cursor = Annotated[int, Field(ge=0, le=40, strict=True)]
PageSize = Annotated[int, Field(ge=1, le=10, strict=True)]
Count = Annotated[int, Field(ge=0, le=1_000_000, strict=True)]


class MediaKind(StrEnum):
    ANIME = "anime"
    MANGA = "manga"
    MANHWA = "manhwa"
    MANHUA = "manhua"
    UNCLASSIFIED = "unclassified"


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceIdentity(Contract):
    provider: Literal["fixture", "wikidata", "myanimelist", "kitsu"]
    source_type: MediaKind
    source_id: SourceId


class Provenance(Contract):
    source_url: str | None = None
    attribution: str
    license: str
    retrieved_at: datetime
    source_revision: int | None = None
    classification_evidence: tuple[str, ...] = ()


class NormalizedTitle(Contract):
    identity: SourceIdentity
    # Kitsu uses manga as a resource namespace even when the reading subtype differs.
    media_kind: MediaKind | None = None
    display_title: ShortText
    original_title: ShortText | None = None
    aliases: tuple[ShortText, ...] = Field(default=(), max_length=20)
    short_description: ShortText | None = None
    origin_country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    format: str | None = None
    release_status: Literal["ongoing", "completed", "upcoming", "unknown"] = "unknown"
    release_year: int | None = Field(default=None, ge=1, le=9999)
    episode_total: Count | None = None
    chapter_total: Count | None = None
    volume_total: Count | None = None
    # A reported count is not proof that a series has completed.
    reported_episode_count: Count | None = None
    reported_chapter_count: Count | None = None
    reported_volume_count: Count | None = None
    source_rating: float | None = None
    source_rating_scale: float | None = None
    synopsis: str | None = None
    start_date: str | None = None  # ISO year, year-month, or full date, as supplied.
    end_date: str | None = None
    genres: tuple[ShortText, ...] | None = None
    categories: tuple[ShortText, ...] | None = None
    episode_duration_minutes: Count | None = None
    # Transient references. Rendering and persistence require separately verified rights.
    poster_reference: str | None = None
    banner_reference: str | None = None
    studios: tuple[ShortText, ...] | None = None
    authors: tuple[ShortText, ...] | None = None
    source_popularity: Count | None = None
    source_rank: Count | None = None
    cover_url: None = None  # No image rights evaluated in this phase.
    provenance: Provenance

    @model_validator(mode="after")
    def validate_counts(self) -> "NormalizedTitle":
        if self.media_kind is not None and (
            (self.media_kind == MediaKind.ANIME) != (self.identity.source_type == MediaKind.ANIME)
        ):
            raise ValueError("Media classification does not match the source resource")
        if self.identity.source_type == MediaKind.ANIME:
            if any(
                value is not None
                for value in (
                    self.chapter_total,
                    self.volume_total,
                    self.reported_chapter_count,
                    self.reported_volume_count,
                )
            ):
                raise ValueError("Anime cannot have chapter or volume totals")
        elif self.episode_total is not None or self.reported_episode_count is not None:
            raise ValueError("Reading media cannot have episode counts")
        return self


class SearchRequest(Contract):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    media_type: MediaKind | None = None
    offset: Cursor = 0
    limit: PageSize = 10


class PageRequest(Contract):
    offset: Cursor = 0
    limit: PageSize = 10


class SearchPage(Contract):
    items: tuple[NormalizedTitle, ...]
    next_offset: Cursor | None = None
    # Bounded general search plus conservative classification is not exhaustive.
    partial_coverage: bool = True


class NormalizedUnit(Contract):
    unit_key: SourceId
    kind: Literal["episode", "chapter", "volume"]
    display_label: ShortText
    order_key: int = Field(ge=0)
    is_extra: bool = False
    title: ShortText | None = None
    air_date: date | None = None
    duration_minutes: Count | None = None


class UnitPage(Contract):
    items: tuple[NormalizedUnit, ...]
    next_offset: Cursor | None = None
    complete_list: bool = False


class RelatedTitle(Contract):
    identity: SourceIdentity
    relationship: str


class RelationPage(Contract):
    items: tuple[RelatedTitle, ...]
    next_offset: Cursor | None = None


class Release(Contract):
    identity: SourceIdentity
    release_date: date | None = None
    certainty: Literal["confirmed", "tentative", "unknown"] = "unknown"


class ReleasePage(Contract):
    items: tuple[Release, ...]
    next_offset: Cursor | None = None


class ProviderCapabilities(Contract):
    provider: Literal["none", "fixture", "wikidata", "myanimelist", "kitsu"]
    media_types: tuple[MediaKind, ...] = ()
    search: bool = False
    detail: bool = False
    units: bool = False
    relations: bool = False
    upcoming_releases: bool = False
    final_totals: bool = False
    reported_episode_counts: bool = False
    covers: bool = False
    network: bool = False
    development_only: bool = True
    partial_coverage: bool = True
    attribution: str | None = None
    cache_ttl_seconds: int = 0
    retention: str = "No persisted provider data"
