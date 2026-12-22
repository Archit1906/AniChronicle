"""Permission-gated candidate presentation, without catalogue ingestion."""

from datetime import date

from app.contracts import draft as d
from app.modules.catalogue.providers.base import (
    DisabledProvider,
    MetadataProvider,
    ProviderDisabled,
)
from app.modules.catalogue.providers.models import MediaKind, NormalizedTitle


def get_candidate_provider() -> MetadataProvider:
    # Neither Kitsu rights nor domain ingestion of Wikidata have been approved.
    # The isolated development proof registry remains independent.
    return DisabledProvider()


def full_date(value: str | None) -> date | None:
    if value and len(value) == 10:
        return date.fromisoformat(value)
    return None


def candidate_view(item: NormalizedTitle) -> d.CatalogueCandidate:
    source = item.identity
    if source.provider not in ("kitsu", "wikidata"):
        raise ProviderDisabled()
    kind = item.media_kind or source.source_type
    start, end = full_date(item.start_date), full_date(item.end_date)
    if start and end and end < start:
        end = None
    rating = (
        d.CommunityRating(value=item.source_rating, scale=item.source_rating_scale)
        if item.source_rating is not None and item.source_rating_scale is not None
        else None
    )
    return d.CatalogueCandidate.model_validate(
        {
            "source": {
                "provider": source.provider,
                "source_type": source.source_type.value,
                "source_id": source.source_id,
                "attribution": item.provenance.attribution,
                "source_url": item.provenance.source_url,
            },
            "medium": "anime" if kind == MediaKind.ANIME else "reading",
            "reading_type": None if kind == MediaKind.ANIME else kind.value,
            "display_title": item.display_title,
            "original_title": item.original_title,
            "aliases": list(item.aliases),
            "format": item.format,
            "synopsis": item.synopsis[:10000] if item.synopsis else None,
            "release_status": item.release_status,
            "start_date": start,
            "end_date": end,
            "genres": list(item.genres) if item.genres is not None else None,
            "categories": list(item.categories) if item.categories is not None else None,
            "episode_total": item.episode_total,
            "chapter_total": item.chapter_total,
            "volume_total": item.volume_total,
            "reported_episode_count": item.reported_episode_count,
            "reported_chapter_count": item.reported_chapter_count,
            "reported_volume_count": item.reported_volume_count,
            "episode_duration_minutes": item.episode_duration_minutes,
            "community_rating": rating,
            # Raw image references stay inside the transient adapter.
            "cover_url": None,
            "banner_url": None,
        }
    )
