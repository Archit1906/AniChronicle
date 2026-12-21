"""Manually run the small public-title coverage probe, never in CI or production."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.modules.catalogue.providers.models import (  # noqa: E402
    MediaKind,
    SearchRequest,
    SourceIdentity,
)
from app.modules.catalogue.providers.registry import build_provider  # noqa: E402


async def main() -> None:
    provider = build_provider(settings())
    if provider.capabilities().provider != "wikidata":
        raise SystemExit("Explicit opt-in to local Wikidata is required.")
    for query in ("Detective School Q", "Solo Leveling", "Star Martial God Technique"):
        page = await provider.search(SearchRequest(query=query))
        print(
            "SEARCH",
            query,
            [(t.identity.source_type.value, t.identity.source_id) for t in page.items],
            "next:",
            page.next_offset,
        )
    for kind, qid in (
        (MediaKind.ANIME, "Q124570859"),
        (MediaKind.MANGA, "Q143830"),
        (MediaKind.MANHWA, "Q106588507"),
        (MediaKind.MANHUA, "Q141674520"),
    ):
        item = await provider.get_title(
            SourceIdentity(provider="wikidata", source_type=kind, source_id=qid)
        )
        print(
            "DETAIL",
            kind.value,
            qid,
            "reported episodes:",
            item.reported_episode_count,
            "final episode total:",
            item.episode_total,
        )


if __name__ == "__main__":
    asyncio.run(main())
