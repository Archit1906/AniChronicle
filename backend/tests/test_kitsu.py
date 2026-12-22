"""Kitsu adapter proofs. Every response and title is original synthetic data."""

import asyncio
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.contracts.draft import LibraryAdd
from app.main import app
from app.modules.auth.verification import AuthenticatedUser, authenticated_user
from app.modules.catalogue.providers.base import (
    FeatureUnavailable,
    InvalidIdentity,
    MalformedResponse,
    ProviderDisabled,
    ProviderError,
    ProviderThrottled,
    TitleNotFound,
)
from app.modules.catalogue.providers.kitsu import KitsuTransport
from app.modules.catalogue.providers.models import (
    MediaKind,
    PageRequest,
    SearchRequest,
    SourceIdentity,
)
from app.modules.catalogue.providers.registry import build_provider, get_provider
from app.modules.core.candidate import get_candidate_provider


def config(**overrides):
    defaults = dict(app_env="test", metadata_provider="kitsu", dev_fixture_mode=True)
    return Settings(_env_file=None, **(defaults | overrides))


def provider(handler, **settings):
    return build_provider(config(**settings), kitsu_transport=httpx.MockTransport(handler))


def source(kind=MediaKind.ANIME, key="42"):
    return SourceIdentity(provider="kitsu", source_type=kind, source_id=key)


def resource(kind="anime", key="42", **attributes):
    attrs = {
        "canonicalTitle": "Synthetic Moon Garden",
        "titles": {"en": "Moon Garden", "ja_jp": "Fictional title"},
        "abbreviatedTitles": ["Moon Garden", "Moon"],
        "description": "An imaginary astronomer cultivates starlight.",
        "subtype": "TV" if kind == "anime" else "manga",
        "status": "finished",
        "startDate": "2024-01-02",
        "endDate": "2024-02-03",
        "episodeCount": 12 if kind == "anime" else None,
        "episodeLength": 24 if kind == "anime" else None,
        "chapterCount": 21 if kind == "manga" else None,
        "volumeCount": 4 if kind == "manga" else None,
        "averageRating": "82.25",
        "popularityRank": 123,
        "ratingRank": 50,
        "posterImage": {"original": "https://media.kitsu.io/synthetic/poster.jpg"},
        "coverImage": {"original": "https://media.kitsu.app/synthetic/banner.jpg"},
    }
    return {
        "id": key,
        "type": kind,
        "attributes": attrs | attributes,
        "relationships": {
            "categories": {"data": [{"id": "6", "type": "categories"}]},
            "genres": {"data": [{"id": "7", "type": "genres"}]},
        },
    }


def included():
    return [
        {"id": "6", "type": "categories", "attributes": {"title": "Synthetic Category"}},
        {"id": "7", "type": "genres", "attributes": {"name": "Synthetic Genre"}},
        {"id": "999", "type": "categories", "attributes": {"title": "Unlinked"}},
    ]


@pytest.mark.parametrize("kind", ["anime", "manga"])
async def test_search_detail_normalizes_documented_fields(kind):
    requests = []

    def handler(request):
        requests.append(request)
        assert request.method == "GET"
        assert request.url.host == "kitsu.app"
        assert request.headers["Accept"] == "application/vnd.api+json"
        assert "Authorization" not in request.headers and "Cookie" not in request.headers
        assert "X-MAL-Client-ID" not in request.headers
        assert request.url.params["include"] == "categories,genres"
        if request.url.path.endswith("/42"):
            data = resource(kind)
        else:
            assert request.url.params["filter[text]"] == "Moon Garden"
            assert request.url.params["page[limit]"] == "10"
            assert request.url.params["page[offset]"] == "0"
            data = [resource(kind)]
        return httpx.Response(200, json={"data": data, "included": included()})

    adapter = provider(handler)
    page = await adapter.search(SearchRequest(query="Moon Garden", media_type=MediaKind(kind)))
    title = page.items[0]
    assert title.identity == source(MediaKind(kind))
    assert title.media_kind == MediaKind(kind)
    assert title.display_title == "Synthetic Moon Garden"
    assert title.aliases == ("Moon Garden", "Fictional title", "Moon")
    assert title.original_title == "Fictional title"
    assert title.release_status == "completed" and title.release_year == 2024
    assert title.start_date == "2024-01-02" and title.end_date == "2024-02-03"
    assert title.source_rating == 82.25 and title.source_rating_scale == 100
    assert title.categories == ("Synthetic Category",)
    assert title.genres == ("Synthetic Genre",)
    assert title.poster_reference == "https://media.kitsu.io/synthetic/poster.jpg"
    assert title.banner_reference == "https://media.kitsu.app/synthetic/banner.jpg"
    assert title.cover_url is None
    assert title.provenance.license == "Permission pending; synthetic fixture only"
    assert (title.episode_total, title.episode_duration_minutes) == (
        (12, 24) if kind == "anime" else (None, None)
    )
    assert (title.chapter_total, title.volume_total) == (
        (21, 4) if kind == "manga" else (None, None)
    )
    detail = await adapter.get_title(title.identity)
    assert detail.identity == title.identity
    assert detail.display_title == title.display_title
    assert detail.provenance.attribution.startswith("Kitsu")
    assert len(requests) == 2
    assert adapter.capabilities().network is False
    assert adapter.capabilities().covers is False
    assert adapter.capabilities().cache_ttl_seconds == 0


@pytest.mark.parametrize(
    ("subtype", "kind"),
    [
        ("manga", MediaKind.MANGA),
        ("manhwa", MediaKind.MANHWA),
        ("manhua", MediaKind.MANHUA),
        ("novel", MediaKind.UNCLASSIFIED),
        ("oneshot", MediaKind.UNCLASSIFIED),
        ("ambiguous", MediaKind.UNCLASSIFIED),
        (None, MediaKind.UNCLASSIFIED),
    ],
)
async def test_reading_classification_is_separate_from_stable_resource_identity(subtype, kind):
    adapter = provider(
        lambda r: httpx.Response(
            200,
            json={
                "data": resource("manga", subtype=subtype)
                if r.url.path.endswith("/42")
                else [resource("manga", subtype=subtype)]
            },
        )
    )
    page = await adapter.search(SearchRequest(query="Moon", media_type=kind))
    title = page.items[0]
    assert title.media_kind == kind
    assert title.identity == source(MediaKind.MANGA)
    assert title.origin_country is None
    assert (await adapter.get_title(title.identity)).media_kind == kind


async def test_unknown_metadata_and_nonfinal_totals():
    raw = resource(
        canonicalTitle=None,
        titles={"en": "Unfinished Fiction"},
        subtype=None,
        status=None,
        episodeCount=12,
        episodeLength=0,
        startDate="2024-02-30",
        endDate=None,
        averageRating="NaN",
        posterImage={"original": "https://foreign.invalid/image"},
        coverImage={"original": "https://media.kitsu.io:444/synthetic/cover.jpg"},
    )
    raw["relationships"] = {}
    adapter = provider(lambda r: httpx.Response(200, json={"data": raw}))
    title = await adapter.get_title(source())
    assert title.display_title == "Unfinished Fiction"
    assert title.release_status == "unknown"
    assert title.episode_total is None and title.reported_episode_count == 12
    assert title.episode_duration_minutes is None
    assert title.start_date is None and title.end_date is None and title.release_year is None
    assert title.source_rating is None and title.source_rating_scale is None
    assert title.categories is None and title.genres is None
    assert title.poster_reference is None and title.banner_reference is None
    assert title.cover_url is None


async def test_bounded_pages_dedupe_distinct_namespaces_and_ignore_upstream_urls():
    calls = []

    def handler(request):
        calls.append(request)
        kind = request.url.path.rsplit("/", 1)[-1]
        return httpx.Response(
            200,
            json={
                "data": [resource(kind), resource(kind)],
                "links": {"next": "https://untrusted.invalid/never-follow"},
            },
        )

    adapter = provider(handler)
    page = await adapter.search(SearchRequest(query="Garden", limit=4))
    assert {entry.identity for entry in page.items} == {source(), source(MediaKind.MANGA)}
    assert page.next_offset == 4
    assert len(calls) == 2
    assert all(call.url.params["page[limit]"] == "2" for call in calls)
    end = await adapter.search(SearchRequest(query="Garden", offset=40, limit=4))
    assert end.next_offset is None
    assert all(call.url.host == "kitsu.app" for call in calls)


async def test_episodes_relationship_and_metadata():
    def handler(request):
        if request.url.path.endswith("/episodes"):
            assert request.url.path == "/api/edge/anime/42/episodes"
            ep = {
                "id": "705",
                "type": "episodes",
                "attributes": {
                    "number": 3,
                    "relativeNumber": 1,
                    "canonicalTitle": "Synthetic Episode",
                    "airDate": "2024-04-02",
                    "length": 24,
                },
                "relationships": {"media": {"data": {"id": "42", "type": "anime"}}},
            }
            missing = {"id": "706", "type": "episodes", "attributes": {"number": None}}
            return httpx.Response(
                200, json={"data": [ep, ep, missing], "links": {"next": "/unused"}}
            )
        assert request.url.path.endswith("/anime/42")
        assert request.url.params["include"] == "mediaRelationships.destination"
        relation = {
            "id": "10",
            "type": "mediaRelationships",
            "attributes": {"role": "adaptation"},
            "relationships": {"destination": {"data": {"id": "42", "type": "manga"}}},
        }
        media = resource()
        media["relationships"]["mediaRelationships"] = {
            "data": [{"id": "10", "type": "mediaRelationships"}] * 2
        }
        return httpx.Response(200, json={"data": media, "included": [relation]})

    adapter = provider(handler)
    page = await adapter.list_units(source(), PageRequest(limit=3))
    assert page.next_offset == 3 and not page.complete_list
    assert len(page.items) == 1
    unit = page.items[0]
    assert unit.unit_key == "705" and unit.display_label == "3" and unit.order_key == 3
    assert unit.title == "Synthetic Episode" and unit.duration_minutes == 24
    assert unit.air_date.isoformat() == "2024-04-02" and not unit.is_extra
    assert (await adapter.list_related(source(), PageRequest())).items[0].identity == source(
        MediaKind.MANGA
    )
    with pytest.raises(FeatureUnavailable):
        await adapter.list_units(source(MediaKind.MANGA), PageRequest())


@pytest.mark.parametrize("bad", [{"id": "43"}, {"type": "manga"}, {"id": "x"}])
async def test_detail_identity_mismatch(bad):
    adapter = provider(lambda r: httpx.Response(200, json={"data": resource() | bad}))
    with pytest.raises(MalformedResponse):
        await adapter.get_title(source())


async def test_invalid_identity_and_bad_collection():
    adapter = provider(lambda r: httpx.Response(200, json={"data": [resource()] * 3}))
    with pytest.raises(InvalidIdentity):
        await adapter.get_title(source(MediaKind.MANHWA))
    with pytest.raises(InvalidIdentity):
        await adapter.get_title(source(key="bad"))
    with pytest.raises(MalformedResponse):
        await adapter.search(SearchRequest(query="Moon", limit=1))
    invalid = provider(lambda r: httpx.Response(200, content=b"not JSON"))
    with pytest.raises(MalformedResponse):
        await invalid.get_title(source())
    oversized = provider(lambda r: httpx.Response(200, content=b"x" * 2_000_001))
    with pytest.raises(MalformedResponse):
        await oversized.get_title(source())


async def test_timeout_retry_and_rate_limit_cooldown():
    calls = 0

    async def timeout(request):
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.1)
        return httpx.Response(200, json={"data": resource()})

    adapter = provider(timeout, kitsu_request_timeout_seconds=0.01)
    with pytest.raises(ProviderError):
        await adapter.get_title(source())
    assert calls == 2

    calls = 0

    def throttled(request):
        nonlocal calls
        calls += 1
        return httpx.Response(429, headers={"Retry-After": "20"})

    adapter = provider(throttled)
    with pytest.raises(ProviderThrottled) as first:
        await adapter.get_title(source())
    assert first.value.retry_after == 20
    with pytest.raises(ProviderThrottled):
        await adapter.search(SearchRequest(query="Moon"))
    assert calls == 1


@pytest.mark.parametrize("status", [500, 502, 503, 504])
async def test_transient_failure_retries_once(status):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return (
            httpx.Response(status) if calls == 1 else httpx.Response(200, json={"data": resource()})
        )

    adapter = provider(handler)
    assert (await adapter.get_title(source())).identity == source()
    assert calls == 2


async def test_not_found_and_redirect_do_not_retry():
    for status, error in [(404, TitleNotFound), (302, ProviderError)]:
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(status, headers={"Location": "https://never.invalid"})

        with pytest.raises(error):
            await provider(handler).get_title(source())
        assert len(requests) == 1


async def test_fallback_keeps_provenance_and_never_substitutes_details():
    def wiki(request):
        if request.url.params["action"] == "wbsearchentities":
            return httpx.Response(200, json={"search": [{"id": "Q42"}]})
        return httpx.Response(
            200,
            json={
                "entities": {
                    "Q42": {
                        "id": "Q42",
                        "labels": {"en": {"value": "Synthetic Fallback"}},
                        "claims": {
                            "P31": [
                                {
                                    "rank": "normal",
                                    "mainsnak": {
                                        "snaktype": "value",
                                        "datavalue": {"value": {"id": "Q63952888"}},
                                    },
                                }
                            ]
                        },
                    }
                }
            },
        )

    adapter = build_provider(
        config(),
        kitsu_transport=httpx.MockTransport(lambda r: httpx.Response(429)),
        wikidata_transport=httpx.MockTransport(wiki),
    )
    page = await adapter.search(SearchRequest(query="Moon", media_type=MediaKind.ANIME))
    assert page.items[0].identity.provider == "wikidata"
    assert (await adapter.get_title(page.items[0].identity)).identity == page.items[0].identity
    with pytest.raises(ProviderThrottled):
        await adapter.get_title(source())


@pytest.mark.parametrize(
    "settings",
    [
        {"kitsu_api_enabled": True},
        {"kitsu_api_base_url": "http://untrusted.invalid"},
        {"kitsu_request_timeout_seconds": 0},
        {"kitsu_request_timeout_seconds": 100},
        {"app_env": "local", "metadata_live_enabled": True},
    ],
)
def test_permission_gate_rejects_live_configuration(settings):
    with pytest.raises(ValidationError):
        config(**settings)


async def test_registry_cannot_select_kitsu_without_mock_transport():
    for value in (config(), config(app_env="local"), config(dev_fixture_mode=False)):
        disabled = build_provider(value)
        assert disabled.capabilities().provider == "none"
        with pytest.raises(ProviderDisabled):
            await disabled.search(SearchRequest(query="Moon"))
    with pytest.raises(ValueError):
        KitsuTransport(config(app_env="local"), httpx.MockTransport(lambda r: httpx.Response(200)))


def test_synthetic_dev_route_and_core_capability_gate():
    adapter = provider(
        lambda r: httpx.Response(200, json={"data": [resource()], "included": included()})
    )
    app.dependency_overrides[get_provider] = lambda: adapter
    try:
        with TestClient(app) as client:
            response = client.get("/v1/dev/metadata/search?q=Moon&media_type=anime")
            assert response.status_code == 200
            assert response.headers["Cache-Control"] == "no-store"
            assert response.json()["items"][0]["identity"]["provider"] == "kitsu"
            assert response.json()["items"][0]["cover_url"] is None
            assert client.get("/v1/capabilities").json()["automatic_discovery"] is False
            assert client.get("/v1/catalog/search").status_code == 401
    finally:
        app.dependency_overrides.pop(get_provider, None)


def test_authenticated_candidate_projection_and_permission_gate():
    user = AuthenticatedUser(uuid4(), uuid4())

    def handler(request):
        if request.url.path.endswith("/42"):
            data = resource("manga", subtype="manhwa")
        else:
            assert request.url.params["filter[text]"] == "Moon"
            data = [resource("manga", subtype="manhwa")]
        return httpx.Response(200, json={"data": data, "included": included()})

    with TestClient(app) as client:
        assert client.get("/v1/catalog/candidates?query=Moon").status_code == 401
        app.dependency_overrides[authenticated_user] = lambda: user
        try:
            unavailable = client.get("/v1/catalog/candidates?query=Moon")
            assert unavailable.status_code == 503
            assert unavailable.json()["error"]["code"] == "PROVIDER_DISABLED"
            assert client.get("/v1/capabilities").json()["automatic_discovery"] is False
            assert client.get("/v1/capabilities").json()["candidate_import"] is False
            # Explicitly injected synthetic adapter only, never a runtime configuration.
            app.dependency_overrides[get_candidate_provider] = lambda: provider(handler)
            page = client.get("/v1/catalog/candidates?query=Moon&media_type=manhwa&limit=2")
            assert page.status_code == 200, page.text
            assert page.headers["Cache-Control"] == "private, no-store"
            item = page.json()["items"][0]
            assert item["reading_type"] == "manhwa"
            assert item["chapter_total"] == 21
            assert item["community_rating"] == {"value": 82.25, "scale": 100.0}
            assert "title_id" not in item and "rating" not in item
            assert item["cover_url"] is None and item["banner_url"] is None
            assert item["source"]["source_type"] == "manga"
            payload = LibraryAdd(operation_id=uuid4(), candidate=item["source"])
            assert payload.candidate.provider == "kitsu"
            assert payload.candidate.source_id == "42"
            detail = client.get("/v1/catalog/candidates/kitsu/manga/42")
            assert detail.status_code == 200
            assert detail.json()["source"] == item["source"]
            assert client.get("/v1/catalog/candidates/kitsu/manhwa/42").status_code == 422
            assert client.get("/v1/catalog/candidates?query=Moon&offset=41").status_code == 422
        finally:
            app.dependency_overrides.pop(get_candidate_provider, None)
            app.dependency_overrides.pop(authenticated_user, None)
