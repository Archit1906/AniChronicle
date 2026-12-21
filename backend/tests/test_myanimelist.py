"""Only original fictional payloads and mock HTTP transports are used here."""

import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import app
from app.modules.catalogue.providers.base import (
    FeatureUnavailable,
    InvalidIdentity,
    MalformedResponse,
    ProviderDisabled,
    ProviderError,
    ProviderThrottled,
    TitleNotFound,
)
from app.modules.catalogue.providers.models import MediaKind, SearchRequest, SourceIdentity
from app.modules.catalogue.providers.registry import build_provider, get_provider

SYNTHETIC_KEY = "synthetic-only-client-id"


def config(**overrides):
    defaults = dict(
        app_env="test",
        metadata_provider="myanimelist",
        dev_fixture_mode=True,
        mal_client_id=SYNTHETIC_KEY,
    )
    return Settings(_env_file=None, **(defaults | overrides))


def adapter(handler, **kwargs):
    return build_provider(config(**kwargs), mal_transport=httpx.MockTransport(handler))


def identity(kind=MediaKind.ANIME, source_id="42", provider="myanimelist"):
    return SourceIdentity(provider=provider, source_type=kind, source_id=source_id)


def fictional(kind):
    return {
        "id": 42,
        "title": "Moonlit Compass",
        "alternative_titles": {
            "en": "Compass at Night",
            "ja": "Moon Compass",
            "synonyms": ["Compass at Night"],
        },
        "synopsis": "An imaginary explorer draws a map.",
        "media_type": "tv" if kind == "anime" else "manga",
        "status": "finished_airing" if kind == "anime" else "finished",
        "start_date": "2024-04",
        "end_date": "2024-09-06",
        "num_episodes": 12 if kind == "anime" else None,
        "num_chapters": 21 if kind == "manga" else None,
        "num_volumes": 3 if kind == "manga" else None,
        "genres": [{"name": "Adventure"}],
        "studios": [{"name": "Fictional Studio"}] if kind == "anime" else None,
        "authors": [{"node": {"first_name": "Fictional", "last_name": "Author"}}]
        if kind == "manga"
        else None,
        "mean": 8.2,
        "popularity": 1234,
        "rank": 55,
        "main_picture": {"large": "https://example.invalid/never-display"},
    }


@pytest.mark.parametrize("kind", list((MediaKind.ANIME, MediaKind.MANGA)))
async def test_search_and_detail(kind):
    requests = []

    def handler(request):
        requests.append(request)
        assert request.method == "GET"
        assert request.url.host == "api.myanimelist.net"
        assert request.headers["X-MAL-Client-ID"] == SYNTHETIC_KEY
        assert SYNTHETIC_KEY not in str(request.url)
        assert request.url.params["fields"].find("alternative_titles") >= 0
        assert "main_picture" not in request.url.params["fields"]
        raw = fictional(kind)
        if request.url.path.endswith("/42"):
            return httpx.Response(200, json=raw)
        assert request.url.path == f"/v2/{kind}"
        assert request.url.params["q"] == "Compass"
        assert request.url.params["offset"] == "0"
        assert request.url.params["limit"] == "2"
        return httpx.Response(
            200,
            json={
                "data": [{"node": raw}, {"node": raw}],
                "paging": {"next": "https://example.invalid"},
            },
        )

    provider = adapter(handler)
    assert not provider.capabilities().network
    assert provider.capabilities().covers is False
    page = await provider.search(SearchRequest(query="Compass", media_type=kind, limit=2))
    assert len(page.items) == 1 and page.next_offset == 2
    title = page.items[0]
    assert title.identity == identity(kind)
    assert title.aliases == ("Compass at Night", "Moon Compass")
    assert title.source_rating == 8.2 and title.source_rating_scale == 10
    assert title.release_year == 2024 and title.start_date == "2024-04"
    assert title.end_date == "2024-09-06" and title.genres == ("Adventure",)
    assert title.cover_url is None
    assert title.source_rank == 55 and title.source_popularity == 1234
    assert title.synopsis == fictional(kind)["synopsis"]
    if kind == MediaKind.ANIME:
        assert title.episode_total == 12 and title.studios == ("Fictional Studio",)
    else:
        assert title.chapter_total == 21 and title.volume_total == 3
        assert title.authors == ("Fictional Author",)
    assert (await provider.get_title(title.identity)).identity == title.identity
    assert len(requests) == 2  # No retained response or metadata cache.


async def test_incomplete_and_identity_distinction():
    def handler(request):
        raw = {"id": 42, "title": "Moonlit Compass", "num_episodes": 0}
        return httpx.Response(200, json={"data": [{"node": raw}]})

    page = await adapter(handler).search(SearchRequest(query="Compass", limit=2))
    assert len(page.items) == 2
    assert {item.identity for item in page.items} == {identity(), identity(MediaKind.MANGA)}
    for item in page.items:
        assert item.release_year is None and item.source_rating is None
        assert item.episode_total is None and item.genres is None
        assert item.chapter_total is None and item.cover_url is None
        assert item.release_status == "unknown"
    assert page.next_offset is None


async def test_reported_reading_counts_and_non_manga_exclusion():
    raw = fictional("manga") | {"status": "currently_publishing"}
    excluded = raw | {"id": 43, "media_type": "light_novel"}
    provider = adapter(
        lambda r: httpx.Response(200, json={"data": [{"node": raw}, {"node": excluded}]})
    )
    page = await provider.search(SearchRequest(query="Compass", media_type=MediaKind.MANGA))
    assert len(page.items) == 1
    item = page.items[0]
    assert item.release_status == "ongoing"
    assert item.reported_chapter_count == 21 and item.reported_volume_count == 3
    assert item.chapter_total is None and item.volume_total is None


async def test_transient_error_retries_successfully():
    count = 0

    def handler(request):
        nonlocal count
        count += 1
        if count == 1:
            return httpx.Response(502)
        return httpx.Response(200, json=fictional("anime"))

    assert (await adapter(handler).get_title(identity())).identity == identity()
    assert count == 2


async def test_pagination_and_unsupported_kind():
    def handler(request):
        assert request.url.params["offset"] == "40"
        return httpx.Response(200, json={"data": [], "paging": {"next": "https://example.invalid"}})

    provider = adapter(handler)
    page = await provider.search(
        SearchRequest(query="Compass", media_type=MediaKind.ANIME, offset=40)
    )
    assert page.next_offset is None
    with pytest.raises(FeatureUnavailable):
        await provider.search(SearchRequest(query="Compass", media_type=MediaKind.MANHWA))
    with pytest.raises(InvalidIdentity):
        await provider.get_title(identity(source_id="invalid"))
    with pytest.raises(InvalidIdentity):
        await provider.get_title(identity(provider="wikidata"))


@pytest.mark.parametrize(
    "overrides",
    [
        {"mal_api_enabled": True},
        {"mal_api_enabled": True, "mal_client_id": ""},
        {"mal_api_base_url": "https://example.invalid/v2"},
        {"mal_request_timeout_seconds": 0},
        {"mal_request_timeout_seconds": 16},
        {"mal_client_id": "my\nsecret"},
    ],
)
def test_invalid_configuration(overrides):
    with pytest.raises(ValidationError) as error:
        config(**overrides)
    assert SYNTHETIC_KEY not in str(error.value)
    assert "my\nsecret" not in str(error.value)


async def test_permission_gate_and_existing_selection():
    assert SYNTHETIC_KEY not in repr(config())
    with pytest.raises(ProviderDisabled):
        await build_provider(config()).search(SearchRequest(query="Compass"))
    with pytest.raises(ProviderDisabled):
        await build_provider(
            config(app_env="local"),
            mal_transport=httpx.MockTransport(lambda r: pytest.fail("unexpected HTTP request")),
        ).search(SearchRequest(query="Compass"))
    with pytest.raises(ValueError):
        build_provider(
            config(mal_client_id=""), mal_transport=httpx.MockTransport(lambda r: pytest.fail())
        )
    wiki = build_provider(
        config(
            app_env="local",
            metadata_provider="wikidata",
            metadata_live_enabled=True,
            dev_fixture_mode=False,
        )
    )
    assert wiki.capabilities().provider == "wikidata"


@pytest.mark.parametrize(
    "status,expected,calls",
    [
        (401, ProviderError, 1),
        (403, ProviderError, 1),
        (404, TitleNotFound, 1),
        (503, ProviderError, 2),
        (302, ProviderError, 1),
    ],
)
async def test_safe_failures(status, expected, calls, caplog):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            status, text=SYNTHETIC_KEY, headers={"Location": "https://example.invalid"}
        )

    with pytest.raises(expected) as error:
        await adapter(handler).get_title(identity())
    assert len(requests) == calls
    assert SYNTHETIC_KEY not in str(error.value) and SYNTHETIC_KEY not in caplog.text


async def test_rate_limit_and_timeout(caplog):
    count = 0

    def limited(request):
        nonlocal count
        count += 1
        return httpx.Response(429, headers={"Retry-After": "30"})

    provider = adapter(limited)
    for _ in range(2):
        with pytest.raises(ProviderThrottled) as error:
            await provider.get_title(identity())
        assert error.value.retry_after == 30
    assert count == 1

    async def timeout(request):
        await asyncio.sleep(0.1)
        return httpx.Response(200, json=fictional("anime"))

    with pytest.raises(ProviderError):
        await adapter(timeout, mal_request_timeout_seconds=0.01).get_title(identity())
    assert SYNTHETIC_KEY not in caplog.text


@pytest.mark.parametrize(
    "raw",
    [
        {},
        {"id": 43, "title": "Other"},
        {"id": "42", "title": "Other"},
        {"id": 42, "title": "Other", "start_date": "2024-20"},
        {"id": 42, "title": "Other", "mean": 11},
    ],
)
async def test_malformed(raw):
    with pytest.raises(MalformedResponse):
        await adapter(lambda r: httpx.Response(200, json=raw)).get_title(identity())


async def test_fallback_routes_exact_identity():
    def wiki(request):
        if request.url.params["action"] == "wbsearchentities":
            return httpx.Response(200, json={"search": [{"id": "Q42"}]})
        return httpx.Response(
            200,
            json={
                "entities": {
                    "Q42": {
                        "id": "Q42",
                        "labels": {"en": {"value": "Moonlit Compass"}},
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

    provider = build_provider(
        config(),
        mal_transport=httpx.MockTransport(lambda r: httpx.Response(429)),
        wikidata_transport=httpx.MockTransport(wiki),
    )
    page = await provider.search(SearchRequest(query="Compass", media_type=MediaKind.ANIME))
    assert page.items[0].identity == identity(source_id="Q42", provider="wikidata")
    assert (await provider.get_title(page.items[0].identity)).identity == page.items[0].identity
    with pytest.raises(ProviderThrottled):
        await provider.get_title(identity())


def test_api_contract_and_credential_protection():
    def handler(request):
        raw = fictional("anime")
        payload = raw if request.url.path.endswith("/42") else {"data": [{"node": raw}]}
        return httpx.Response(200, json=payload)

    provider = adapter(handler)
    try:
        app.dependency_overrides[get_provider] = lambda: provider
        with TestClient(app) as client:
            response = client.get("/v1/dev/metadata/titles/myanimelist/anime/42")
            assert response.status_code == 200
            assert response.headers["Cache-Control"] == "no-store"
            assert response.json()["identity"]["provider"] == "myanimelist"
            assert SYNTHETIC_KEY not in response.text
            result = client.get("/v1/dev/metadata/search?q=Compass&media_type=anime")
            assert result.status_code == 200 and len(result.json()["items"]) == 1
            assert SYNTHETIC_KEY not in result.text
            assert not any(client.get("/v1/capabilities").json().values())
    finally:
        app.dependency_overrides.clear()
