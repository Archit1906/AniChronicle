"""Original fictional titles. Never copy a real user's catalogue or external imagery."""

from datetime import UTC, datetime

from .base import InvalidIdentity, TitleNotFound, UnsupportedFeatures
from .models import (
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


def fixture_identity(media: MediaKind, key: str) -> SourceIdentity:
    return SourceIdentity(provider="fixture", source_type=media, source_id=key)


def _title(media: MediaKind, key: str, name: str, **fields: object) -> NormalizedTitle:
    return NormalizedTitle.model_validate(
        {
            "identity": fixture_identity(media, key),
            "display_title": name,
            "provenance": Provenance(
                attribution="AniChronicles fictional development fixtures",
                license="Original synthetic data; development/testing only",
                retrieved_at=datetime.now(UTC),
                classification_evidence=("explicit synthetic media type",),
            ),
            **fields,
        }
    )


class FixtureProvider(UnsupportedFeatures):
    def __init__(self) -> None:
        self.titles = (
            _title(
                MediaKind.ANIME,
                "lantern-s1",
                "Lantern Orbit",
                episode_total=12,
                release_status="completed",
                aliases=("The Lantern Orbit",),
            ),
            _title(
                MediaKind.ANIME,
                "lantern-s2",
                "Lantern Orbit: Second Flight",
                release_status="ongoing",
            ),
            _title(MediaKind.MANGA, "lantern-manga", "Lantern Orbit", release_status="ongoing"),
            _title(
                MediaKind.MANHWA,
                "violet-observatory",
                "Violet Observatory",
                release_status="ongoing",
            ),
            _title(
                MediaKind.MANHUA,
                "cloud-crane",
                "Cloud Crane Ledger",
                chapter_total=35,
                volume_total=4,
            ),
        )

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider="fixture",
            media_types=tuple(kind for kind in MediaKind if kind != MediaKind.UNCLASSIFIED),
            search=True,
            detail=True,
            units=True,
            relations=True,
            final_totals=True,
            partial_coverage=False,
            attribution="AniChronicles fictional development fixtures",
        )

    async def get_title(self, identity: SourceIdentity) -> NormalizedTitle:
        if identity.provider != "fixture":
            raise InvalidIdentity()
        for item in self.titles:
            if item.identity == identity:
                return item
        raise TitleNotFound()

    async def search(self, request: SearchRequest) -> SearchPage:
        q = request.query.casefold()
        matches = [
            title
            for title in self.titles
            if (request.media_type is None or title.identity.source_type == request.media_type)
            and any(q in text.casefold() for text in (title.display_title, *title.aliases))
        ]
        end = request.offset + request.limit
        return SearchPage(
            items=tuple(matches[request.offset : end]),
            next_offset=end if end < len(matches) and end <= 40 else None,
            partial_coverage=False,
        )

    async def list_units(self, identity: SourceIdentity, page: PageRequest) -> UnitPage:
        title = await self.get_title(identity)
        if title.identity.source_type == MediaKind.ANIME:
            items = tuple(
                NormalizedUnit(
                    unit_key=f"ep-{i}", kind="episode", display_label=str(i), order_key=i * 1000
                )
                for i in range(1, (title.episode_total or 2) + 1)
            )
            complete = title.episode_total is not None
        else:
            # Exact label strings deliberately exercise chapter 0, fractional and bonus.
            items = (
                NormalizedUnit(unit_key="c0", kind="chapter", display_label="0", order_key=0),
                NormalizedUnit(unit_key="c1", kind="chapter", display_label="1", order_key=1000),
                NormalizedUnit(unit_key="c12", kind="chapter", display_label="12", order_key=12000),
                NormalizedUnit(
                    unit_key="c12-5", kind="chapter", display_label="12.5", order_key=12500
                ),
                NormalizedUnit(
                    unit_key="bonus",
                    kind="chapter",
                    display_label="Bonus 1",
                    order_key=13000,
                    is_extra=True,
                ),
                NormalizedUnit(unit_key="v1", kind="volume", display_label="1", order_key=1000),
            )
            complete = False
        end = page.offset + page.limit
        return UnitPage(
            items=items[page.offset : end],
            complete_list=complete,
            next_offset=end if end < len(items) and end <= 40 else None,
        )

    async def list_related(self, identity: SourceIdentity, page: PageRequest) -> RelationPage:
        await self.get_title(identity)
        links = {
            "lantern-s1": (
                RelatedTitle(
                    identity=fixture_identity(MediaKind.ANIME, "lantern-s2"), relationship="sequel"
                ),
            ),
            "lantern-s2": (
                RelatedTitle(
                    identity=fixture_identity(MediaKind.ANIME, "lantern-s1"), relationship="prequel"
                ),
            ),
            "lantern-manga": (
                RelatedTitle(
                    identity=fixture_identity(MediaKind.ANIME, "lantern-s1"),
                    relationship="adaptation",
                ),
            ),
        }.get(identity.source_id, ())
        return RelationPage(items=links[page.offset : page.offset + page.limit])
